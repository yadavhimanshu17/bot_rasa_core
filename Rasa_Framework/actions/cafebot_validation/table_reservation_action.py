from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

from typing import Any, Dict, List, Text
import uuid
import datetime
import requests

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8000"



# Helper function
def extract_table_id_from_text(text: str):
    if not text:
        return None

    parts = text.upper().split()

    for part in parts:
        if part.startswith("RES-"):
            return part

    return None




# =====================================================
# SET TABLE FLOW
# =====================================================

class ActionSetTableFlow(Action):

    def name(self) -> Text:
        return "action_set_table_flow"

    def run(self, dispatcher, tracker, domain):

        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")

        return [
            SlotSet("active_flow", "table"),
            SlotSet("generic_id", "GEN_TABLE_RESERVATION"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]


# =====================================================
# CHECK TABLE AVAILABILITY (DYNAMIC FROM SHEET)
# =====================================================

class ActionCheckTableAvailability(Action):

    def name(self) -> Text:
        return "action_check_table_availability"

    def run(self, dispatcher, tracker, domain):

        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        party_size = int(tracker.get_slot("numeric_value") or 0)

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        available_tables = []

        for r in rows:
            data = r.get("data_json", {})

            capacity = data.get("table_capacity", 0)

            if party_size <= capacity:
                available_tables.append(data)

        if not available_tables:
            dispatcher.utter_message(
                "⚠️ Sorry, no tables available for your party size."
            )
            return []

        buttons = []

        for idx, t in enumerate(available_tables[:5], start=1):
            buttons.append({
                "title": f"{t['table_type']} | {t['seating_type']} | Seats: {t['table_capacity']}",
                "payload": f"SELECT {t['reservation_id']}"
            })

        dispatcher.utter_message(
            text="Here are available tables matching your request:",
            buttons=buttons
        )

        return [
            SlotSet("available_table_list", available_tables)
        ]


# =====================================================
# USER SELECTS TABLE OPTION
# =====================================================

class ActionSelectTableOption(Action):

    def name(self) -> Text:
        return "action_select_table_option"

    def run(self, dispatcher, tracker, domain):

        selected_option = tracker.get_slot("selected_table_option")

        tables = tracker.get_slot("available_table_list") or []

        try:
            index = int(selected_option) - 1
            selected = tables[index]
        except:
            dispatcher.utter_message("Please select a valid table option.")
            return []

        dispatcher.utter_message(
            text="✅ Table selected. Please provide your details to continue."
        )

        return [
            SlotSet("table_type", selected["table_type"]),
            SlotSet("seating_type", selected["seating_type"]),
            SlotSet("table_capacity", selected["table_capacity"])
        ]


class ActionCaptureTableSelection(Action):

    def name(self):
        return "action_capture_table_selection"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")

        res_id = extract_table_id_from_text(user_text)

        if not res_id:
            dispatcher.utter_message("Please select a valid table option.")
            return []

        tables = tracker.get_slot("available_table_list") or []

        selected = next(
            (t for t in tables if t["reservation_id"] == res_id),
            None
        )

        if not selected:
            dispatcher.utter_message("Selected table not found.")
            return []

        dispatcher.utter_message(
            text="✅ Table selected. Please provide your details to continue."
        )

        return [
            SlotSet("reservation_id", res_id),
            SlotSet("table_type", selected.get("table_type")),
            SlotSet("seating_type", selected.get("seating_type")),
            SlotSet("table_capacity", selected.get("table_capacity"))
        ]



# =====================================================
# FINALIZE TABLE RESERVATION (REPORT INSERT)
# =====================================================

class ActionPrepareTableReservation(Action):

    def name(self) -> Text:
        return "action_prepare_table_reservation"

    def run(self, dispatcher, tracker, domain):

        if not tracker.get_slot("table_type"):
            dispatcher.utter_message(
                "Please select a table before confirming the reservation."
            )
            return []

        reservation_id = str(uuid.uuid4())

        report_payload = {
            "reservation_id": reservation_id,
            "reservation_date": tracker.get_slot("reservation_date"),
            "reservation_start_time": tracker.get_slot("preferred_time"),
            "reservation_end_time": tracker.get_slot("preferred_time"),
            "party_size": tracker.get_slot("numeric_value"),
            "table_type": tracker.get_slot("table_type"),
            "seating_type": tracker.get_slot("seating_type"),
            "table_capacity": tracker.get_slot("table_capacity"),
            "smoking_allowed": tracker.get_slot("smoking_allowed"),
            "occasion_type": tracker.get_slot("occasion_type"),
            "customer_name": tracker.get_slot("customer_name"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "customer_email": tracker.get_slot("customer_email"),
            "reservation_status": "confirmed",
            "meta": {
                "channel": tracker.get_slot("channel"),
                "source": "rasa",
                "flow": "table"
            }
        }

        final_payload = {"fields": report_payload}

        try:
            resp = requests.post(
                f"{BACKEND_BASE_URL}/reports",
                json={
                    "client_id": tracker.get_slot("client_id"),
                    "generic_id": tracker.get_slot("generic_id"),
                    "report_data": final_payload,
                },
                timeout=10,
            )

            resp.raise_for_status()

        except Exception:
            dispatcher.utter_message(
                "⚠️ Unable to complete your table reservation right now."
            )
            return []

        dispatcher.utter_message(
            text=(
                "🪑 **Table Reservation Confirmed**\n\n"
                f"Reservation ID: {reservation_id}\n"
                f"Table: {tracker.get_slot('table_type')}\n"
                f"Seats: {tracker.get_slot('table_capacity')}\n"
                f"Date: {tracker.get_slot('reservation_date')}\n"
                f"Time: {tracker.get_slot('preferred_time')}\n\n"
                "Thank you for choosing us! 😊"
            )
        )

        return [
            SlotSet("reservation_id", reservation_id),
            SlotSet("active_flow", None),
            SlotSet("numeric_value", None),
            SlotSet("reservation_date", None),
            SlotSet("preferred_time", None),
            SlotSet("smoking_allowed", None),
            SlotSet("occasion_type", None),
            SlotSet("selected_table_option", None),
            SlotSet("table_type", None),
            SlotSet("seating_type", None),
            SlotSet("table_capacity", None),
            SlotSet("customer_name", None),
            SlotSet("customer_phone", None),
            SlotSet("customer_email", None),
            SlotSet("available_table_list", None),
        ]


# =====================================================
# CANCEL TABLE FLOW
# =====================================================

class ActionCancelTable(Action):

    def name(self) -> Text:
        return "action_cancel_table"

    def run(self, dispatcher, tracker, domain):

        dispatcher.utter_message("❌ Table reservation cancelled.")

        return [
            SlotSet("active_flow", None),
            SlotSet("numeric_value", None),
            SlotSet("reservation_date", None),
            SlotSet("preferred_time", None),
            SlotSet("smoking_allowed", None),
            SlotSet("occasion_type", None),
            SlotSet("selected_table_option", None),
            SlotSet("table_type", None),
            SlotSet("seating_type", None),
            SlotSet("table_capacity", None),
            SlotSet("available_table_list", None),
        ]
