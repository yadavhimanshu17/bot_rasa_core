from typing import Any, Dict, List, Text
from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet, FollowupAction
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict
from rasa_sdk.forms import Action
from datetime import datetime
from rasa_sdk.events import SlotSet, ConversationPaused, ConversationResumed
from rasa_sdk.events import SessionStarted, ActionExecuted
import httpx
import os
import logging

from .db import save_submission
from psycopg2 import sql
from actions.db import get_conn, put_conn, ensure_registry_and_schema, write_bot_report


CENTRAL_BASE = os.getenv("CENTRAL_GATEWAY_URL", "http://localhost:8000")
logger = logging.getLogger(__name__)




# -------------------
# Demo Form Submission
# -------------------
class ActionSubmitDemoForm(Action):
    def name(self) -> Text:
        return "action_submit_demo_form"

    async def run(
        self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: DomainDict
    ) -> List[Dict[Text, Any]]:
        payload = {
            "client_id": tracker.get_slot("client_id"),
            "service_type": tracker.get_slot("service_type"),
            "client_name": tracker.get_slot("client_name"),
            "client_email": tracker.get_slot("client_email"),
            "client_phone": tracker.get_slot("client_phone"),
            "demo_date": tracker.get_slot("demo_date"),
            "demo_time": tracker.get_slot("demo_time"),
            "notes": tracker.get_slot("notes") or "",
        }

        client_id = payload["client_id"]
        try:
            save_submission(payload, client_id, "demo_requests")
            dispatcher.utter_message(text="✅ Thanks! Your demo request has been submitted. 🎉")
        except Exception as e:
            dispatcher.utter_message(text=f"❌ Failed to save demo request: {e}")

        return [
            SlotSet("requested_slot", None),
            # SlotSet("client_id", None),
            SlotSet("service_type", None),
            SlotSet("client_name", None),
            SlotSet("client_email", None),
            SlotSet("client_phone", None),
            SlotSet("demo_date", None),
            SlotSet("demo_time", None),
            SlotSet("notes", None),
        ]


# -------------------
# Support Form Submission
# -------------------
class ActionSubmitSupportForm(Action):
    def name(self) -> Text:
        return "action_submit_support_form"

    async def run(
        self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]
    ) -> List[Dict[Text, Any]]:
        payload = {
            "client_id": tracker.get_slot("client_id"),
            "ticket_subject": tracker.get_slot("ticket_subject"),
            "ticket_description": tracker.get_slot("ticket_description"),
            "priority": tracker.get_slot("priority"),
            "client_name": tracker.get_slot("client_name"),
            "client_email": tracker.get_slot("client_email"),
            "client_phone": tracker.get_slot("client_phone"),
        }

        client_id = payload["client_id"]
        try:
            save_submission(payload, client_id, "customer_support")
            dispatcher.utter_message(text="✅ Your support ticket has been submitted. Our team will contact you soon.")
        except Exception as e:
            dispatcher.utter_message(text=f"❌ Failed to submit ticket: {e}")

        return [
            SlotSet("requested_slot", None),
            # SlotSet("client_id", None),
            SlotSet("ticket_subject", None),
            SlotSet("ticket_description", None),
            SlotSet("priority", None),
            SlotSet("client_name", None),
            SlotSet("client_email", None),
            SlotSet("client_phone", None),
        ]


# -------------------
# Pricing Fetch
# -------------------
class ActionFetchPricing(Action):
    def name(self) -> Text:
        return "action_fetch_pricing"

    async def run(
        self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]
    ) -> List[Dict[Text, Any]]:

        client_id = tracker.get_slot("client_id")
        service_type = tracker.get_slot("service_type")

        if not client_id:
            dispatcher.utter_message(
                text="Please provide your Client ID (e.g., CFSD001) so I can fetch pricing for you."
            )
            return []

        if not service_type:
            dispatcher.utter_message(
                text="Please specify which service pricing you want (chatbot, whatsapp_api, bulk_email, bulk_sms)."
            )
            return []

        registry = ensure_registry_and_schema(client_id, "pricing")
        schema_name = registry["schema_name"]
        generic_id = registry["generic_id"]  # <-- Get the CORRECT ID
        table_name = registry["schema_structure"].get("table")
        
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        """
                        SELECT plan_name, price, currency, features, validity
                        FROM {}.{}
                        WHERE service_type = %s
                        ORDER BY price ASC
                        """
                    ).format(sql.Identifier(schema_name), sql.Identifier(table_name)),
                    [service_type.lower()],
                )
                rows = cur.fetchall()

            if not rows:
                dispatcher.utter_message(
                    text=f"Currently there are no pricing plans configured for *{service_type}*."
                )
                write_bot_report(
                    client_id,
                    generic_id,  
                    {
                        "event": "pricing_view",
                        "service_type": service_type,
                        "result": "no_plans",
                        "requested_at": datetime.utcnow().isoformat() + "Z",
                    },
                )
                return [ SlotSet("service_type", None)]

            lines = []
            for r in rows:
                plan_name = r.get("plan_name")
                price = r.get("price")
                currency = r.get("currency") or "INR"
                validity = r.get("validity") or ""
                features = r.get("features") or ""

                block = (
                    f"💼 *{plan_name}* — {price} {currency} "
                    f"{('('+validity+')') if validity else ''}\n"
                    f"• Features: {features}"
                )
                lines.append(block)

            message = f"Here are the pricing plans for *{service_type}*:\n\n" + "\n\n".join(lines)
            dispatcher.utter_message(text=message)

            write_bot_report(
                client_id,
                generic_id,  
                {
                    "event": "pricing_view",
                    "service_type": service_type,
                    "result": "ok",
                    "plans_shown": [
                        {
                            "plan_name": r.get("plan_name"),
                            "price": float(r.get("price") or 0),
                            "currency": r.get("currency"),
                            "validity": r.get("validity"),
                        }
                        for r in rows
                    ],
                    "requested_at": datetime.utcnow().isoformat() + "Z",
                },
            )

        finally:
            put_conn(conn)

        return [ SlotSet("service_type", None)]
    

# -------------------
# Escalate to Agent (UPDATED)
# -------------------
class ActionEscalateToAgent(Action):
    def name(self): return "action_escalate_to_agent"

    async def run(self, dispatcher, tracker, domain):
        sender_id = tracker.sender_id # Format: "client_id:channel:raw_id" [cite: 103, 121]
        
        parts = sender_id.split(":", 2)
        if len(parts) != 3:
            logger.error(f"Cannot parse sender_id: {sender_id}. Expected 'client_id:channel:user_id'")
            dispatcher.utter_message(text="Sorry, your account could not be identified for live support.")
            return []

        client_id, channel, raw_id = parts[0], parts[1], parts[2]

        payload = {
            "client_id": client_id,
            "user_id": sender_id, # Poora sender_id as unique user identifier
            "channel": channel,
            "sender_raw_id": raw_id,
            "message": "User requested live agent"
        }
        
        try:
            async with httpx.AsyncClient() as client:
                # Naya endpoint: /handoff/start [cite: 113, 134]
                resp = await client.post(f"{CENTRAL_BASE}/handoff/start", json=payload)
                resp.raise_for_status() # Error ke liye check karega
                data = resp.json()
                session_id = data.get("session_id")

                dispatcher.utter_message(response="utter_escalating")
                dispatcher.utter_message(json_message={"event": "handoff", "session_id": session_id})

                return [
                    ConversationPaused(),
                    SlotSet("live_agent_active", True),
                    SlotSet("live_agent_session_id", session_id),
                    SlotSet("client_id", client_id),
                    SlotSet("channel_name", channel)
                ]
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 503:
                dispatcher.utter_message(text="All our agents are busy right now. Please try again in a few moments.")
            else:
                logger.error(f"Handoff failed: {e.response.text}")
                dispatcher.utter_message(text="Sorry, I couldn't connect you to an agent due to a technical issue.")
            return []
        except Exception as e:
            logger.exception(f"Handoff failed with an unexpected error: {e}")
            dispatcher.utter_message(text="Sorry, an unexpected error occurred while connecting you to an agent.")
            return []

# -------------------
# End Agent Session (NEW)
# -------------------
class ActionEndAgentSession(Action):
    def name(self) -> Text: return "action_end_agent_session"

    async def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        session_id = tracker.get_slot("live_agent_session_id")
        if not session_id:
            return [] # Koi active session nahi hai

        try:
            async with httpx.AsyncClient() as client:
                # Naya endpoint: /handoff/complete [cite: 114]
                await client.post(f"{CENTRAL_BASE}/handoff/complete", json={"session_id": session_id})
        except Exception as e:
            logger.error(f"Could not end session {session_id}: {e}")
            # Agar fail ho jaaye, toh user ko batayein lekin bot ko resume na karein
            dispatcher.utter_message(text="There was an issue ending the session. Please ask the agent to end it manually.")
            return []

        dispatcher.utter_message(response="utter_end_agent_session")
        return [
            ConversationResumed(),
            SlotSet("live_agent_active", False),
            SlotSet("live_agent_session_id", None),
        ]

class ActionSessionStart(Action):
    def name(self) -> Text: 
        return "action_session_start"

    async def run(
        self,
        dispatcher: "CollectingDispatcher",
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        
        events = [SessionStarted()]
        sender_id = tracker.sender_id
        
        parts = sender_id.split(":", 2) 

        if len(parts) >= 2:
            client_id = parts[0]
            channel_name = parts[1] 
            
            events.append(SlotSet("client_id", client_id))
            
            events.append(SlotSet("channel_name", channel_name))

        events.append(ActionExecuted("action_listen"))
        
        return events
        
        