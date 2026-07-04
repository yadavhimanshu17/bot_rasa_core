from dotenv import load_dotenv
load_dotenv()


import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

import os
from typing import Text
import requests
import uuid
import datetime

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

# 🧠 Supabase via utility
from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8001")


# Helper for Calculation Class price
def calculate_price(base_price, travel_class, passengers):
    travel_class = (travel_class or "economy").lower()

    multiplier_map = {
        "economy": 1.0,
        "premium": 1.4,
        "business": 1.9
    }

    multiplier = multiplier_map.get(travel_class, 1.0)
    return int(base_price * multiplier * passengers)



# =========================================================
# SET FLIGHT FLOW
# =========================================================
class ActionSetFlightFlow(Action):
    def name(self) -> Text:
        return "action_set_flight_flow"

    def run(self, dispatcher, tracker, domain):
        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")
        tenant_id = metadata.get("tenant_id")

        print("DEBUG CLIENT_ID =", client_id)
        print("DEBUG TENANT_ID =", tenant_id)
        print("DEBUG CHANNEL =", channel)

        return [
            SlotSet("active_flow", "flight"),
            SlotSet("generic_id", "GEN_FLIGHT"),
            SlotSet("client_id", client_id),
            SlotSet("tenant_id", tenant_id),
            SlotSet("channel", channel),
            SlotSet("flight_page", 1),
        ]



# =========================================================
# STORE SELECTED FLIGHT (from button)
# =========================================================
class ActionStoreSelectedFlight(Action):
    def name(self) -> Text:
        return "action_store_selected_flight"

    def run(self, dispatcher, tracker, domain):
        text = tracker.latest_message.get("text", "")
        flight_id = text.replace("FLIGHT", "").strip()

        if not flight_id:
            dispatcher.utter_message("❌ Invalid flight selection.")
            return []

        return [SlotSet("selected_flight_id", flight_id)]




# =========================================================
# MODIFY SEARCH FIELDS
# =========================================================
class ActionModifyDepartureDate(Action):
    def name(self) -> Text:
        return "action_modify_departure_date"

    def run(self, dispatcher, tracker, domain):
        return [SlotSet("start_date", None),
                SlotSet("end_date", None),
                SlotSet("flight_page", 1)]





class ActionModifySourceCity(Action):
    def name(self) -> Text:
        return "action_modify_source_city"

    def run(self, dispatcher, tracker, domain):
        return [SlotSet("source_city", None), SlotSet("flight_page", 1)]




class ActionModifyDestinationCity(Action):
    def name(self) -> Text:
        return "action_modify_destination_city"

    def run(self, dispatcher, tracker, domain):
        return [SlotSet("destination_city", None), SlotSet("flight_page", 1)]


# =========================================================
# SHOW MORE FLIGHTS  (Hotel pattern)
# =========================================================
class ActionShowMoreFlights(Action):
    def name(self) -> Text:
        return "action_show_more_flights"

    def run(self, dispatcher, tracker, domain):

        flights = tracker.get_slot("selected_flight_data") or []
        current_index = tracker.get_slot("flight_display_index") or 0

        if not flights:
            dispatcher.utter_message("No more flights to show. Please start a new search.")
            return []

        next_batch = flights[current_index: current_index + 2]

        if not next_batch:
            dispatcher.utter_message("No more flights available.")
            return []

        message = ["✈️ **More Flight Options**\n────────────────────────"]
        buttons = []

        passengers = int(tracker.get_slot("numeric_value") or 1)

        for idx, r in enumerate(next_batch, start=1):
            f = r["data_json"]
            base = f.get("base_fare") or 0
            discount = f.get("partner_discount") or 0
            final = f.get("final_fare") or (base - discount)

            total = calculate_price(final, tracker.get_slot("travel_class"), passengers)
            travel_class = tracker.get_slot("travel_class") or "Economy"

            message.append(
            f"""
            ✈️ {f.get('airline')}

            {f.get('origin')} → {f.get('destination')}

            Flight: {f.get('flight_number')}

            Departure: {str(f.get('departure_time','')).split('T')[0]}

            Price: ₹{final}
            """
            )
            buttons.append({
                "title": f"Book {f.get('flight_number')}",
                "payload": f"FLIGHT {r['id']}"
            })

        new_index = current_index + 2

        if new_index < len(flights):
            buttons.append({
                "title": "Show More Flights",
                "payload": "/flight_show_more"
            })

        dispatcher.utter_message(
            text="\n".join(message),
            buttons=buttons
        )

        return [
            SlotSet("flight_display_index", new_index)
        ]




# =========================================================
# SEARCH FLIGHTS  (INDEX BASED PAGINATION)
# =========================================================
class ActionSearchFlights(Action):
    def name(self) -> Text:
        return "action_search_flights"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        tenant_id = tracker.get_slot("tenant_id")
        generic_id = tracker.get_slot("generic_id")

        print("FLIGHT TENANT_ID =", tenant_id)
        print("FLIGHT GENERIC_ID =", generic_id)

        source = (tracker.get_slot("source_city") or "").upper()
        destination = (tracker.get_slot("destination_city") or "").upper()
        passengers = int(tracker.get_slot("numeric_value") or 1)

        rows = fetch_sheet_rows(
            tenant_id=tenant_id,
            generic_id=generic_id,
            filters={
                "origin": source,
                "destination": destination
            }
        )

        if not rows:
            dispatcher.utter_message(response="utter_no_flights_found")
            return []

        display_flights = rows[:2]

        message = ["🎯 **Top flight options for your route**\n────────────────────────"]
        buttons = []

        for r in display_flights:
            f = r["data_json"]
            base = f.get("base_fare") or 0
            discount = f.get("partner_discount") or 0
            final = f.get("final_fare") or (base - discount)

            total = calculate_price(final, tracker.get_slot("travel_class"), passengers)

            travel_class = tracker.get_slot("travel_class") or "Economy"
            passengers = int(tracker.get_slot("numeric_value") or 1)

            message.append(
            f"""
            ✈️ {f.get('airline')}

            {f.get('origin')} → {f.get('destination')}

            Flight: {f.get('flight_number')}

            Departure: {str(f.get('departure_time','')).split('T')[0]}

            Price: ₹{final}
            """
            )

            buttons.append({
                "title": f"Book {f.get('flight_number')}",
                "payload": f"FLIGHT {r['id']}"
            })


        if len(rows) > 2:
            buttons.append({
                "title": "Show More Flights",
                "payload": "/flight_show_more"
            })

        dispatcher.utter_message(
            text="\n".join(message),
            buttons=buttons
        )

        return [
            SlotSet("selected_flight_data", rows),
            SlotSet("flight_display_index", 2)
        ]



# =========================================================
# CREATE BOOKING
# =========================================================
class ActionCreateFlightBooking(Action):

    def name(self) -> Text:
        return "action_create_flight_booking"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        if tracker.get_slot("requested_slot") is not None:
            return []

        selected_id_raw = tracker.get_slot("selected_flight_id")
        if not selected_id_raw:
            dispatcher.utter_message("❌ Please select a flight first.")
            return []

        selected_id = int(selected_id_raw)
        all_flights = tracker.get_slot("selected_flight_data") or []

        selected_flight = next((f["data_json"] for f in all_flights if f["id"] == selected_id), None)

        if not selected_flight:
            dispatcher.utter_message("❌ Selected flight not found. Please search again.")
            return []

        passengers = int(tracker.get_slot("numeric_value") or 1)
        base_price = selected_flight.get("base_fare") or selected_flight.get("final_fare") or 0
        final_fare = calculate_price(base_price, tracker.get_slot("travel_class"), passengers)

        booking_id = str(uuid.uuid4())
        ticket_number = str(uuid.uuid4())[:12].upper()
        pnr = str(uuid.uuid4())[:6].upper()
        issued_at = datetime.datetime.utcnow().isoformat()

        payload = {
            "booking_id": booking_id,

            "customer_name": tracker.get_slot("customer_name"),
            "customer_email": tracker.get_slot("customer_email"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "traveler_passport": tracker.get_slot("traveler_passport"),

            "origin": selected_flight.get("origin"),
            "destination": selected_flight.get("destination"),
            "departure_time": selected_flight.get("departure_time"),
            "arrival_time": selected_flight.get("arrival_time"),
            "return_date": (selected_flight.get("return_date") or "").split("T")[0],
            "duration": selected_flight.get("duration"),

            "airline": selected_flight.get("airline"),
            "flight_number": selected_flight.get("flight_number"),
            "travel_class": tracker.get_slot("travel_class"),
            "passengers": passengers,

            "base_fare": selected_flight.get("base_fare"),
            "partner_discount": selected_flight.get("partner_discount"),
            "final_fare": selected_flight.get("final_fare"),
            "total_paid": final_fare,

            "seats_available": selected_flight.get("seats_available"),
            "amenities": selected_flight.get("amenities"),

            "pnr": pnr,
            "ticket_number": ticket_number,
            "booking_status": "confirmed",
            "payment_status": "paid",

            "booked_at": issued_at,
            "channel": tracker.get_slot("channel"),
            "completed_at": issued_at
        }

        try:
            client_id = tracker.get_slot("client_id")

            url = (
                f"{BACKEND_BASE_URL}/report/submit/"
                f"{client_id}/f64bf354-361e-4df5-bc40-16c1aa5473d2"
            )

            print("=" * 80)
            print("REPORT URL =", url)
            print("REPORT PAYLOAD =", payload)
            print("=" * 80)

            resp = requests.post(
                url,
                json=payload,
                timeout=10
            )

            print("REPORT STATUS =", resp.status_code)
            print("REPORT RESPONSE =", resp.text)

            resp.raise_for_status()

            data = resp.json()
        except Exception as e:
            print("=" * 80)
            print("REPORT SUBMIT FAILED")
            print(e)
            print("=" * 80)

            dispatcher.utter_message(
                text="❌ Booking failed. Please try again.",
                buttons=[
                    {
                        "title": "🏠 Main Menu",
                        "payload": "/greet"
                    }
                ]
            )
            return []

        confirmation_text = f"""
        🎉 FLIGHT BOOKING CONFIRMED!

        ━━━━━━━━━━━━━━━━━━━━━━━━━━

        ✈️ FLIGHT DETAILS
        • From: {tracker.get_slot("source_city")}
        • To: {tracker.get_slot("destination_city")}
        • Departure: {tracker.get_slot("start_date")}
        • Return: {tracker.get_slot("end_date")}
        • Flight Number: {payload["flight_number"]}
        • Class: {tracker.get_slot("travel_class")}
        • Passengers: {passengers}

        👤 TRAVELER DETAILS
        • Name: {tracker.get_slot("customer_name")}
        • Email: {tracker.get_slot("customer_email")}
        • Phone: {tracker.get_slot("customer_phone")}
        • Passport: {tracker.get_slot("traveler_passport")}

        🎟 TICKET INFO
        • PNR: {pnr}
        • Ticket Number: {ticket_number}

        💰 Total Paid: ₹{final_fare}

        Thank you for booking with us 😊
        """

        dispatcher.utter_message(
            text=confirmation_text.strip(),
            buttons=[
                {
                    "title": "Book Another Flight",
                    "payload": "/flight_search"
                },
                {
                    "title": "Flight Alerts",
                    "payload": "/check_flight_alerts"
                },
                {
                    "title": "Back to Menu",
                    "payload": "/greet"
                }
            ]
        )

        return [
            # 🧳 Persistent booking info
            SlotSet("booking_id", booking_id),
            SlotSet("pnr", pnr),
            SlotSet("ticket_number", ticket_number),
            SlotSet("flight_number", payload["flight_number"]),
            # 🧹 Clear flight workspace
            SlotSet("active_flow", None),
            SlotSet("generic_id", None),
            SlotSet("flight_page", 1),
            SlotSet("channel", None),
            SlotSet("tenant_id", None),
            SlotSet("client_id", None),

            SlotSet("source_city", None),
            SlotSet("destination_city", None),
            SlotSet("start_date", None),
            SlotSet("end_date", None),
            SlotSet("numeric_value", None),
            SlotSet("travel_class", None),

            SlotSet("selected_flight_id", None),
            SlotSet("selected_flight_data", None),
            SlotSet("alternatives", None),
            SlotSet("expected_price", None),
            SlotSet("proceed_price_change", None),

            SlotSet("traveler_passport", None),
        ]
