from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))


from typing import Any, Dict, List, Text
import requests
import uuid
import datetime
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet, FollowupAction

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8000"


# =========================================================
# SET CATERING FLOW
# =========================================================
class ActionSetCateringFlow(Action):
    def name(self) -> Text:
        return "action_set_catering_flow"

    def run(self, dispatcher, tracker, domain) -> List[Dict]:

        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")

        return [
            SlotSet("active_flow", "catering"),
            SlotSet("generic_id", "GEN_CATERING_ORDER"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]



# Helper Function

def extract_catering_id_from_text(text: str) -> str | None:
    if not text:
        return None

    parts = text.upper().split()

    for part in parts:
        if part.startswith("CAT"):
            return part

    return None


# =========================================================
# START CATERING
# =========================================================
class ActionStartCatering(Action):
    def name(self) -> Text:
        return "action_start_catering"

    def run(self, dispatcher, tracker, domain) -> List[Dict]:
        dispatcher.utter_message("Sure! Let's arrange catering for your event.")
        return []


# =========================================================
# SEARCH PACKAGES (DIRECT SUPABASE)
# =========================================================
class ActionSearchCatering(Action):
    def name(self) -> Text:
        return "action_search_catering"

    def run(self, dispatcher, tracker, domain):

        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        party_size = int(tracker.get_slot("numeric_value") or 0)

        packages = []

        for r in rows:
            data = r.get("data_json", {})

            if not data.get("is_active"):
                continue

            min_people = data.get("min_people", 0)
            max_people = data.get("max_people", 999999)

            if party_size < min_people or party_size > max_people:
                continue

            packages.append(data)

        if not packages:
            dispatcher.utter_message("⚠️ No standard package fits your requirements.")
            return [FollowupAction("action_handle_catering_constraints")]

        buttons = [
            {
                "title": f"{p['catering_package_name']} | ₹{p['base_price']} + ₹{p['price_per_person']}/person",
                "payload": f"SELECT {p['catering_package_id']}",
            }
            for p in packages[:5]
        ]

        dispatcher.utter_message(
            "🍱 Here are the available catering packages:",
            buttons=buttons
        )

        return [SlotSet("catering_package_list", packages)]


# =========================================================
# HANDLE CONSTRAINTS → CUSTOM BUILD ONLY
# =========================================================
class ActionHandleCateringConstraints(Action):
    def name(self) -> Text:
        return "action_handle_catering_constraints"

    def run(self, dispatcher, tracker, domain):

        dispatcher.utter_message(
            "Your requirements don't match our standard packages. "
            "Let's build a custom package for you.\n\n"
            "How many people will be attending?"
        )

        return [
            SlotSet("numeric_value", None),
            FollowupAction("catering_details_form")
        ]


class ActionCaptureCateringSelection(Action):

    def name(self):
        return "action_capture_catering_selection"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")

        pkg_id = extract_catering_id_from_text(user_text)

        if not pkg_id:
            dispatcher.utter_message("Please select a valid catering package.")
            return []

        packages = tracker.get_slot("catering_package_list") or []

        pkg = next(
            (p for p in packages if p["catering_package_id"] == pkg_id),
            None
        )

        if not pkg:
            dispatcher.utter_message("Selected package not found.")
            return []

        dispatcher.utter_message(
            text=f"✅ You selected: {pkg.get('catering_package_name')}"
        )

        return [
            SlotSet("catering_package_id", pkg_id),
            SlotSet("catering_package_name", pkg.get("catering_package_name"))
        ]





# =========================================================
# PREPARE ORDER (LOCAL VALIDATION)
# =========================================================
class ActionPrepareCatering(Action):
    def name(self) -> Text:
        return "action_prepare_catering"

    def run(self, dispatcher, tracker, domain):

        package_id = tracker.get_slot("catering_package_id")
        party_size = int(tracker.get_slot("numeric_value") or 0)

        packages = tracker.get_slot("catering_package_list") or []

        selected = None

        for p in packages:
            if p.get("catering_package_id") == package_id:
                selected = p
                break

        if not selected:
            dispatcher.utter_message("⚠️ Selected package not found.")
            return []

        min_people = selected.get("min_people", 0)
        max_people = selected.get("max_people", 999999)

        if party_size < min_people or party_size > max_people:
            dispatcher.utter_message(
                "This configuration is not feasible. Let me show you the closest alternatives."
            )
            return [FollowupAction("action_fetch_catering_alternatives")]

        total_price = selected.get("base_price") + (
            selected.get("price_per_person") * party_size
        )

        dispatcher.utter_message(
            f"📄 Catering Summary\n"
            f"Package: {selected['catering_package_name']}\n"
            f"Guests: {party_size}\n"
            f"Total: ₹{total_price}",
            buttons=[
                {"title": "✔ Confirm", "payload": "/confirm_catering_order"},
                {"title": "✏ Modify", "payload": "/modify_package"},
                {"title": "✖ Cancel", "payload": "/cancel_catering"}
            ]
        )

        return [SlotSet("total_price", total_price)]


# =========================================================
# FETCH ALTERNATIVES (LOCAL LOGIC)
# =========================================================
class ActionFetchCateringAlternatives(Action):
    def name(self) -> Text:
        return "action_fetch_catering_alternatives"

    def run(self, dispatcher, tracker, domain):

        party_size = int(tracker.get_slot("numeric_value") or 0)

        packages = tracker.get_slot("catering_package_list") or []

        alternatives = []

        for p in packages:
            alternatives.append({
                "catering_package_id": p.get("catering_package_id"),
                "catering_package_name": p.get("catering_package_name"),
                "estimated_price": p.get("base_price") + (
                    p.get("price_per_person") * party_size
                )
            })

        if not alternatives:
            dispatcher.utter_message("No alternative packages available.")
            return []

        buttons = [
            {
                "title": f"{a['catering_package_name']} | ₹{a['estimated_price']}",
                "payload": f'/select_catering_package{{"catering_package_id":"{a["catering_package_id"]}"}}'
            }
            for a in alternatives[:5]
        ]

        dispatcher.utter_message(
            "Here are the closest alternatives:",
            buttons=buttons
        )

        return []


# =========================================================
# FINALIZE ORDER → REPORT ENDPOINT (VISA PATTERN)
# =========================================================
class ActionFinalizeCatering(Action):
    def name(self) -> Text:
        return "action_finalize_catering"

    def run(self, dispatcher, tracker, domain):

        order_id = str(uuid.uuid4())

        payload = {
            "order_id": order_id,
            "catering_package_id": tracker.get_slot("catering_package_id"),
            "catering_package_name": tracker.get_slot("catering_package_name"),
            "party_size": tracker.get_slot("numeric_value"),
            "event_date": tracker.get_slot("start_date"),
            "delivery_time": tracker.get_slot("delivery_time"),
            "customizations": tracker.get_slot("customizations") or {},
            "total_price": tracker.get_slot("total_price"),
            "customer_name": tracker.get_slot("customer_name"),
            "customer_email": tracker.get_slot("customer_email"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "status": "confirmed",
            "booked_at": datetime.datetime.utcnow().isoformat(),
            "meta": {
                "channel": tracker.get_slot("channel"),
                "source": "rasa",
                "flow": "catering"
            }
        }

        final_payload = {
            "fields": payload
        }

        try:
            resp = requests.post(
                f"{BACKEND_BASE_URL}/reports",
                json={
                    "client_id": tracker.get_slot("client_id"),
                    "generic_id": tracker.get_slot("generic_id"),
                    "report_data": final_payload
                },
                timeout=15
            )

            resp.raise_for_status()
            data = resp.json()

        except Exception as e:
            dispatcher.utter_message("⚠️ Unable to complete your catering booking.")
            return []

        dispatcher.utter_message(
            f"🏢 Catering Booked Successfully!\n\n"
            f"Order ID: {order_id}\n"
            f"Total: ₹{tracker.get_slot('total_price')}\n\n"
            f"Thank you for choosing us!"
        )

        return []


# =========================================================
# CANCEL FLOW
# =========================================================
class ActionCancelCatering(Action):
    def name(self) -> Text:
        return "action_cancel_catering"

    def run(self, dispatcher, tracker, domain):

        dispatcher.utter_message("❌ Catering process cancelled.")

        return [
            SlotSet("active_flow", None),
            SlotSet("generic_id", None),
            SlotSet("catering_package_id", None),
            SlotSet("catering_package_list", None),
            SlotSet("numeric_value", None),
            SlotSet("start_date", None),
            SlotSet("delivery_time", None),
            SlotSet("total_price", None),
        ]



