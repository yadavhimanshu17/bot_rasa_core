from typing import Any, Dict, List, Text
from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet, FollowupAction
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict
from rasa_sdk.forms import Action
from datetime import datetime
from rasa_sdk.events import SlotSet, ConversationPaused, ConversationResumed
from rasa_sdk.events import SessionStarted, ActionExecuted
import asyncio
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
                    generic_id,  # <-- USE THE CORRECT ID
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
                generic_id,  # <-- USE THE CORRECT ID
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
# Escalate to Agent
# -------------------
class ActionEscalateToAgent(Action):
    def name(self):
        return "action_escalate_to_agent"

    async def run(self, dispatcher, tracker, domain):
        client_id = tracker.get_slot("client_id") or (
            tracker.sender_id.split("_")[0] if "_" in tracker.sender_id else "CFSD001"
        )
        user_id = tracker.sender_id

        payload = {
            "client_id": client_id,
            "user_id": user_id,
            "channel": "web",
            "sender_raw_id": user_id,
            "message": "User requested live agent",
        }

        async with httpx.AsyncClient() as client:
            r = await client.post(
                f"{CENTRAL_BASE}/live_agent_sessions/start",
                json=payload,
                timeout=10.0,
            )
            r.raise_for_status()
            data = r.json()

        session_id = data.get("session_id")

        print(f"[ESCALATE] client_id={client_id} user_id={user_id} session_id={session_id}")

        dispatcher.utter_message(response="utter_escalating")

        dispatcher.utter_message(json_message={"event": "handoff", "session_id": session_id})

        return [
            ConversationPaused(),
            SlotSet("live_agent_active", True),
            SlotSet("live_agent_session_id", session_id),
            SlotSet("client_id", client_id),
        ]


# -------------------
# End Agent Session
# -------------------
class ActionEndAgentSession(Action):
    def name(self):
        return "action_end_agent_session"

    async def run(self, dispatcher, tracker, domain):
        session_id = tracker.get_slot("live_agent_session_id")
        if session_id:
            async with httpx.AsyncClient() as client:
                await client.post(f"{CENTRAL_BASE}/live_agent_sessions/end/{session_id}")

        dispatcher.utter_message(text="✅ Live agent session ended. Resuming bot...")

        return [
            SlotSet("live_agent_active", False),
            SlotSet("live_agent_session_id", None),
            FollowupAction("action_resume")   
        ]


# -------------------
# Resume Action (Sahi Code)
# -------------------
class ActionResume(Action):
    def name(self) -> Text:
        return "action_resume"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:

        dispatcher.utter_message(text="🤖 Bot is now active again. How can I help you?")
        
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
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        
        events = [SessionStarted()] 
        
        
        metadata = tracker.get_slot("session_started_metadata") or {}
        
        client_id_from_metadata = metadata.get("client_id")
        if client_id_from_metadata:
            client_id = client_id_from_metadata.upper().strip()
            events.append(SlotSet("client_id", client_id))
            logger.info(f"SessionStart: Set client_id={client_id}")
        else:
            logger.warning("SessionStart: No client_id in metadata")
        
        channel = metadata.get("client_channel")
        if channel:
            events.append(SlotSet("channel_name", channel.lower()))
            logger.info(f"SessionStart: Set channel_name={channel}")
        
        events.append(SlotSet("requested_slot", None))
        
        events.append(ActionExecuted("utter_greet"))
        events.append(ActionExecuted("action_listen"))

        return events