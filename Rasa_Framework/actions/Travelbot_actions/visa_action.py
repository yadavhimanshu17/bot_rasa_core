from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

from typing import Text
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet
import datetime
import uuid
import requests

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8000"


# =====================================================
# SET VISA FLOW
# =====================================================
class ActionSetVisaFlow(Action):
    def name(self) -> Text:
        return "action_set_visa_flow"

    def run(self, dispatcher, tracker, domain):
        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")
        
        return [
            SlotSet("active_flow", "visa"),
            SlotSet("generic_id", "GEN_VISA"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]


# =====================================================
# CHECK VISA REQUIREMENTS
# =====================================================
class ActionCheckVisa(Action):
    def name(self) -> Text:
        return "action_check_visa"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        rows = fetch_sheet_rows(
            client_id=tracker.get_slot("client_id"),
            generic_id=tracker.get_slot("generic_id"),
            filters={
                "nationality": tracker.get_slot("nationality"),
                "destination_country": tracker.get_slot("destination_country"),
                "destination_city": tracker.get_slot("destination_city"),
            }
        )

        if not rows:
            dispatcher.utter_message(
                text="We could not find visa details for your query.",
                buttons=[
                    {"title": "🏠 Main Menu", "payload": "/greet"}
                ]
            )
            return []

        req = rows[0]["data_json"]

        events = [
            SlotSet("visa_required", req.get("visa_required")),
            SlotSet("visa_type", req.get("visa_type")),
            SlotSet("visa_status", req.get("visa_status")),
            SlotSet("cost_usd", req.get("cost_usd")),
            SlotSet("stay_duration_days", req.get("stay_duration_days")),
            SlotSet("destination_country", req.get("destination_country")),
            SlotSet("destination_city", req.get("destination_city")),
        ]

        msg = f"""
📋 VISA REQUIREMENTS

• Nationality: {tracker.get_slot('nationality')}
• Destination: {req.get('destination_country')} ({req.get('destination_city')})

• Visa Required: {req.get('visa_required')}
• Visa Type: {req.get('visa_type')}
• Status: {req.get('visa_status')}
• Approx Cost: ${req.get('cost_usd')}
• Stay Duration: {req.get('stay_duration_days')} days
"""

        # IF VISA NOT REQUIRED
        if str(req.get("visa_required")).lower() in ["no", "visa-free", "visa free"]:

            final_text = msg + "\n\n✅ You don’t need a visa for this trip."

            dispatcher.utter_message(
                text=final_text.strip(),
                buttons=[
                    {"title": "🏠 Main Menu", "payload": "/greet"}
                ]
            )
            return events

        # IF VISA REQUIRED
        dispatcher.utter_message(
            text=msg.strip() + "\n\nWould you like assistance with visa processing?",
            buttons=[
                {"title": "Yes – Need Help", "payload": "/visa_assistance_yes"},
                {"title": "No Thanks", "payload": "/deny"},
                {"title": "🏠 Main Menu", "payload": "/greet"}
            ]
        )

        return events


# =====================================================
# CREATE VISA ASSISTANCE LOG
# =====================================================
class ActionCreateVisaAssistanceLog(Action):
    def name(self) -> Text:
        return "action_create_visa_assistance_log"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        msg = tracker.latest_message or {}
        raw = (
            msg.get("text")
            or msg.get("metadata", {}).get("postback_payload")
            or msg.get("metadata", {}).get("payload")
            or ""
        ).lower()

        if not tracker.get_slot("service_level"):
            if "document" in raw:
                service_level = "document_review"
            elif "express" in raw:
                service_level = "express_service"
            elif "full" in raw:
                service_level = "full_service"
            else:
                service_level = None
        else:
            service_level = tracker.get_slot("service_level")

        if not service_level:
            dispatcher.utter_message(
                text="❌ Service selection missing. Please choose again.",
                buttons=[
                    {"title": "🏠 Main Menu", "payload": "/greet"}
                ]
            )
            return []

        payload = {
            "ticket_id": str(uuid.uuid4()),
            "nationality": tracker.get_slot("nationality"),
            "destination_country": tracker.get_slot("destination_country"),
            "destination_city": tracker.get_slot("destination_city"),
            "visa_required": tracker.get_slot("visa_required"),
            "visa_type": tracker.get_slot("visa_type"),
            "visa_status": tracker.get_slot("visa_status"),
            "cost_usd": tracker.get_slot("cost_usd"),
            "stay_duration_days": tracker.get_slot("stay_duration_days"),
            "assistance_requested": "yes",
            "service_level": service_level,
            "customer_name": tracker.get_slot("customer_name"),
            "customer_email": tracker.get_slot("customer_email"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "status": "created",
            "created_at": datetime.datetime.utcnow().isoformat(),
            "meta": {
                "channel": tracker.get_slot("channel"),
                "source": "rasa",
                "flow": "visa"
            }
        }

        final_payload = {"fields": payload}

        try:
            resp = requests.post(
                f"{BACKEND_BASE_URL}/reports",
                json={
                    "client_id": tracker.get_slot("client_id"),
                    "generic_id": tracker.get_slot("generic_id"),
                    "report_data": final_payload
                },
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception:
            dispatcher.utter_message(
                text="❌ Couldn't register visa assistance.",
                buttons=[
                    {"title": "🏠 Main Menu", "payload": "/greet"}
                ]
            )
            return []

        ticket_id = data.get("id")

        confirmation_text = f"""
✅ VISA ASSISTANCE REQUEST CONFIRMED!

━━━━━━━━━━━━━━━━━━━━━━━━━━

🌍 VISA DETAILS
• Nationality: {tracker.get_slot("nationality")}
• Destination: {tracker.get_slot("destination_country")} - {tracker.get_slot("destination_city")}
• Visa Required: {tracker.get_slot("visa_required")}
• Visa Type: {tracker.get_slot("visa_type")}
• Status: {tracker.get_slot("visa_status")}
• Approx Cost: ${tracker.get_slot("cost_usd")}
• Stay Duration: {tracker.get_slot("stay_duration_days")} days

🛎 SERVICE DETAILS
• Service Level: {service_level}

👤 CUSTOMER INFORMATION
• Name: {tracker.get_slot("customer_name")}
• Email: {tracker.get_slot("customer_email")}
• Phone: {tracker.get_slot("customer_phone")}

🎫 TICKET INFORMATION
• Ticket ID: {ticket_id}
• Status: Created
• Requested At: {datetime.datetime.utcnow().strftime('%d-%m-%Y %H:%M')}

Our visa team will contact you shortly 😊
"""

        dispatcher.utter_message(
            text=confirmation_text.strip(),
            buttons=[
                {"title": "🏠 Main Menu", "payload": "/greet"}
            ]
        )

        return [
            SlotSet("service_level", service_level),
            SlotSet("ticket_id", ticket_id),
            SlotSet("assistance_requested", "yes"),

            SlotSet("active_flow", None),
            SlotSet("generic_id", None),
            SlotSet("nationality", None),
            SlotSet("destination_country", None),
            SlotSet("destination_city", None),
            SlotSet("visa_required", None),
            SlotSet("visa_type", None),
            SlotSet("visa_status", None),
            SlotSet("stay_duration_days", None),
            SlotSet("cost_usd", None),
        ]


# =====================================================
# CAPTURE VISA SERVICE
# =====================================================
class ActionCaptureVisaService(Action):
    def name(self) -> Text:
        return "action_capture_visa_service"

    def run(self, dispatcher, tracker, domain):

        msg = tracker.latest_message or {}
        raw = (
            msg.get("text")
            or msg.get("metadata", {}).get("postback_payload")
            or msg.get("metadata", {}).get("payload")
            or ""
        ).lower()

        if "document" in raw:
            service = "document_review"
        elif "express" in raw:
            service = "express_service"
        elif "full" in raw:
            service = "full_service"
        else:
            dispatcher.utter_message(
                text="❌ Please choose a valid service option.",
                buttons=[
                    {"title": "🏠 Main Menu", "payload": "/greet"}
                ]
            )
            return []

        return [SlotSet("service_level", service)]
