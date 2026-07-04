from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

import os
import requests
import datetime
import uuid
from typing import Any, Text, Dict, List

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet, AllSlotsReset

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8001")


# -----------------------------------------------------
# 🔧 HELPERS
# -----------------------------------------------------
def _format_package_search_brief(pkg: Dict[str, Any]) -> str:
    price = pkg.get("base_price") or 0
    savings = pkg.get("partner_savings") or 0

    return (
        f"📦 {pkg.get('package_name')} ({pkg.get('package_id')})\n"
        f"──────────────────────────────\n"
        f"📍 Destination: {pkg.get('destination')}\n"
        f"🕒 Duration: {pkg.get('duration')}\n"
        f"👥 Group Size: {pkg.get('group_size')}\n\n"
        f"💰 Price: ₹{price} per person\n"
        f"💡 You Save: ₹{savings}\n"
    )



def _format_package_card(pkg: Dict[str, Any]) -> str:
    price = pkg.get("base_price") or 0
    savings = pkg.get("partner_savings") or 0

    includes_list = pkg.get("includes") or []
    if isinstance(includes_list, str):
        includes_list = [i.strip() for i in includes_list.split(",")]

    includes = " • ".join(includes_list)

    hotel_info = pkg.get("hotels") or "Not specified"

    is_active = pkg.get("is_active", False)
    status = "🟢 Available Now" if is_active else "🔴 Currently Unavailable"

    itinerary_raw = pkg.get("itinerary") or "Itinerary not available"
    itinerary_lines = itinerary_raw.split(";")
    itinerary_formatted = "\n".join([f"• {line.strip()}" for line in itinerary_lines if line.strip()])

    return (
        f"📦 {pkg.get('package_name')} ({pkg.get('package_id')})\n"
        f"──────────────────────────────\n"
        f"📍 Destination: {pkg.get('destination')}\n"
        f"🕒 Duration: {pkg.get('duration')}\n"
        f"👥 Group Size: {pkg.get('group_size')}\n\n"

        f"📅 Available From: {pkg.get('available_from')}\n"
        f"📅 Available To: {pkg.get('available_to')}\n"
        f"{status}\n\n"

        f"🏨 Hotel / Stay: {hotel_info}\n\n"

        f"💰 Price: ₹{price} per person\n"
        f"💡 You Save: ₹{savings}\n\n"

        f"✨ Includes: {includes}\n\n"

        f"🗺️ Itinerary:\n{itinerary_formatted}"
    )




def extract_package_id_from_text(text: str) -> str | None:
    if not text:
        return None

    parts = text.upper().split()
    for part in parts:
        if part.startswith("PKG_"):
            return part

    return None


# -----------------------------------------------------
# 🎯 FLOW SET
# -----------------------------------------------------

class ActionSetPackageFlow(Action):
    def name(self) -> Text:
        return "action_set_package_flow"

    def run(self, dispatcher, tracker, domain):
        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")
        tenant_id = metadata.get("tenant_id")
        
        print("=" * 80)
        print("PACKAGE FLOW START")
        print("METADATA =", metadata)
        print("CLIENT_ID =", client_id)
        print("TENANT_ID =", tenant_id)
        print("CHANNEL =", channel)
        print("=" * 80)
        

        return [
            SlotSet("active_flow", "package"),
            SlotSet("generic_id", "GEN_PACKAGE"),
            SlotSet("client_id", client_id),
            SlotSet("tenant_id",tenant_id),
            SlotSet("channel", channel),
            
        ]


# -----------------------------------------------------
# 🔍 SEARCH PACKAGES
# -----------------------------------------------------

class ActionPackageSearch(Action):
    def name(self) -> Text:
        return "action_package_search"

    def run(self, dispatcher, tracker, domain):

        destination_city = tracker.get_slot("destination_city")
        print("="*80)
        print("DESTINATION SLOT =", destination_city)
        print("="*80)

        rows = fetch_sheet_rows(
            tenant_id=tracker.get_slot("tenant_id"),
            generic_id=tracker.get_slot("generic_id"),
            filters={
                "destination": destination_city
            }
        )

        if not rows:
            dispatcher.utter_message("😕 No packages found.")
            return []

        packages = [r["data_json"] for r in rows]

        display_packages = packages[:2]

        text = "✨ Top Packages Found:\n\n"

        buttons = []

        for pkg in display_packages:
            text += _format_package_search_brief(pkg) + "\n\n"

            buttons.append({
                "title": f"View {pkg['package_name']}",
                "payload": f"DETAILS {pkg['package_id']}"
            })

        if len(packages) > 2:
            buttons.append({
                "title": "Show More",
                "payload": "/package_show_more"
            })

        dispatcher.utter_message(text=text.strip(), buttons=buttons)

        return [
            SlotSet("package_last_packages", packages),
            SlotSet("package_display_index", 2)
        ]


class ActionPackageShowMore(Action):
    def name(self):
        return "action_package_show_more"

    def run(self, dispatcher, tracker, domain):

        packages = tracker.get_slot("package_last_packages") or []
        current_index = tracker.get_slot("package_display_index") or 0

        next_batch = packages[current_index: current_index + 2]

        if not next_batch:
            dispatcher.utter_message("No more packages to show.")
            return []

        text = "Here are more packages:\n\n"
        buttons = []

        for pkg in next_batch:
            text += _format_package_search_brief(pkg) + "\n\n"

            buttons.append({
                "title": f"View {pkg['package_name']}",
                "payload": f"DETAILS {pkg['package_id']}"
            })

        new_index = current_index + 2

        if new_index < len(packages):
            buttons.append({
                "title": "Show More",
                "payload": "/package_show_more"
            })

        dispatcher.utter_message(text=text.strip(), buttons=buttons)

        return [
            SlotSet("package_display_index", new_index)
        ]



# -----------------------------------------------------
# 📄 PACKAGE DETAILS
# -----------------------------------------------------

class ActionPackageShowDetails(Action):
    def name(self) -> Text:
        return "action_package_show_details"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")
        pkg_id = extract_package_id_from_text(user_text)

        if not pkg_id:
            dispatcher.utter_message("Please click on a package to view details.")
            return []


        rows = fetch_sheet_rows(
            tenant_id=tracker.get_slot("tenant_id"),
            generic_id=tracker.get_slot("generic_id"),
            filters={
                "package_id": pkg_id
            }
        )

        if not rows:
            dispatcher.utter_message("Invalid package.")
            return []

        pkg = rows[0]["data_json"]

        text = _format_package_card(pkg) + "\n\nWould you like to book this package?"

        dispatcher.utter_message(
            text=text,
            buttons=[
                {"title": "Book Now", "payload": f"BOOK {pkg_id}"},
                {"title": "See Alternatives", "payload": "/package_ask_alternatives"},
            ],
        )


        return [
            SlotSet("package_id", pkg_id),
            SlotSet("package_name", pkg.get("package_name"))
        ]


# -----------------------------------------------------
# 🧠 NEW ACTION – CAPTURE PACKAGE SELECTION
# -----------------------------------------------------

class ActionCapturePackageSelection(Action):
    def name(self):
        return "action_capture_package_selection"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")

        pkg_id = extract_package_id_from_text(user_text)

        if not pkg_id:
            dispatcher.utter_message("Please select a valid package.")
            return []

        packages = tracker.get_slot("package_last_packages") or []

        pkg = next((p for p in packages if p["package_id"] == pkg_id), None)

        if not pkg:
            dispatcher.utter_message("Selected package not found.")
            return []

        return [
            SlotSet("package_id", pkg_id),
            SlotSet("package_name", pkg.get("package_name"))
        ]


# -----------------------------------------------------
# 🧾 BOOK PACKAGE
# -----------------------------------------------------

class ActionPackageBook(Action):
    def name(self) -> Text:
        return "action_package_book"

    def run(self, dispatcher, tracker, domain):

        pkg_id = tracker.get_slot("package_id")

        if not pkg_id:
            dispatcher.utter_message("Please select a package first.")
            return []

        customer_name = tracker.get_slot("customer_name")
        customer_email = tracker.get_slot("customer_email")
        customer_phone = tracker.get_slot("customer_phone")
        travellers = int(tracker.get_slot("numeric_value") or 1)

        if not all([customer_name, customer_email, customer_phone]):
            dispatcher.utter_message("Please complete your booking details.")
            return []

        packages = tracker.get_slot("package_last_packages") or []

        pkg_data = next((p for p in packages if p["package_id"] == pkg_id), {})

        base_price = pkg_data.get("base_price", 0)
        total_amount = base_price * travellers

        booking_id = str(uuid.uuid4())

        payload = {
            "booking_id": booking_id,
            "package_id": pkg_id,
            "package_name": pkg_data.get("package_name"),
            "destination": pkg_data.get("destination"),
            "duration": pkg_data.get("duration"),
            "base_price": base_price,
            "travellers": travellers,
            "total_amount": total_amount,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "booked_at": datetime.datetime.utcnow().isoformat(),
            "status": "confirmed",
        }

        final_payload = payload
        
        try:
            client_id = tracker.get_slot("client_id")

            url = (
                f"{BACKEND_BASE_URL}/report/submit/"
                f"{client_id}/f69300bb-729b-4fee-912a-18a24d04de87"
            )

            print("=" * 80)
            print("REPORT URL =", url)
            print("REPORT PAYLOAD =", final_payload)
            print("=" * 80)

            resp = requests.post(
                url,
                json=final_payload,
                timeout=10
            )

            print("REPORT STATUS =", resp.status_code)
            print("REPORT RESPONSE =", resp.text)

            resp.raise_for_status()

            data = resp.json()
        except Exception:
            dispatcher.utter_message("❌ Package booking failed. Please try again.")
            return []

        confirmation_text = (
            "🎉 PACKAGE BOOKING CONFIRMED!\n\n"

            "──────────────────────────────\n"
            "📦 PACKAGE DETAILS\n\n"

            f"• Package: {pkg_data.get('package_name')}\n"
            f"• Package ID: {pkg_id}\n"
            f"• Destination: {pkg_data.get('destination')}\n"
            f"• Duration: {pkg_data.get('duration')}\n"
            f"• Base Price: ₹{base_price} per person\n"
            f"• Travelers: {travellers}\n"
            f"• Total Amount Paid: ₹{total_amount}\n\n"

            "──────────────────────────────\n"
            "👤 CUSTOMER DETAILS\n\n"

            f"• Name: {customer_name}\n"
            f"• Email: {customer_email}\n"
            f"• Phone: {customer_phone}\n\n"

            "──────────────────────────────\n"
            "📘 BOOKING INFO\n\n"

            f"• Booking ID: {booking_id}\n"
            "• Status: Confirmed\n"
            f"• Booked At: {datetime.datetime.utcnow().strftime('%d-%m-%Y %H:%M')}\n\n"

            "Thank you for choosing us! 😊"
        )

        dispatcher.utter_message(
            text=confirmation_text.strip(),
            buttons=[
                {
                    "title": "Start Package Booking",
                    "payload": "/package_inquiry"
                },
                {
                    "title": "Back to Menu",
                    "payload": "/greet"
                }
            ]
        )


        return [
            SlotSet("booking_id", booking_id),
            SlotSet("active_flow", None),
            SlotSet("package_id", None),
            SlotSet("package_name", None),
        ]


# -----------------------------------------------------
# 🔄 ALTERNATIVES
# -----------------------------------------------------

class ActionPackageAlternatives(Action):
    def name(self):
        return "action_package_alternatives"

    def run(self, dispatcher, tracker, domain):

        current_pkg_id = tracker.get_slot("package_id")

        rows = fetch_sheet_rows(
            tenant_id=tracker.get_slot("tenant_id"),
            generic_id=tracker.get_slot("generic_id"),
            filters={
                "is_active": True
            }
        )
        packages = [
            r["data_json"] for r in rows
            if r["data_json"]["package_id"] != current_pkg_id
        ][:1]

        if not packages:
            dispatcher.utter_message("Sorry, no alternative packages available right now.")
            return []

        pkg = packages[0]

        text = "✨ <b>Here is an alternative package:</b>\n\n"
        text += _format_package_search_brief(pkg)

        buttons = [
            {"title": f"View {pkg['package_name']}", "payload": f"DETAILS {pkg['package_id']}"},
            {"title": f"Book {pkg['package_name']}", "payload": f"BOOK {pkg['package_id']}"}
        ]

        dispatcher.utter_message(text=text, buttons=buttons)

        return [
            SlotSet("package_last_packages", packages),   
            SlotSet("package_id", pkg["package_id"]),     
            SlotSet("package_name", pkg["package_name"])
        ]


class ActionResetPackageFlow(Action):
    def name(self):
        return "action_reset_package_flow"

    def run(self, dispatcher, tracker, domain):

        dispatcher.utter_message("🔄 Starting a fresh package search for you...")

        return [
            AllSlotsReset(),
            SlotSet("active_flow", None),
            SlotSet("package_id", None),
            SlotSet("package_name", None),
            SlotSet("package_last_packages", None),
            SlotSet("package_display_index", None),
            SlotSet("destination_city", None)
        ]