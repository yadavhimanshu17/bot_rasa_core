# actions/hotel_actions.py

from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

import os
import json
import requests
# import datetime
import uuid
from typing import Any, Dict, List, Text
from datetime import datetime
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import (
    SlotSet,
    EventType,
    UserUtteranceReverted,
    
    
)

# 🧠 SAME SUPABASE UTILITY PATTERN AS FLIGHT
from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8001")


# ---------------------------------------------------------
# SET HOTEL FLOW
# ---------------------------------------------------------
class ActionSetHotelFlow(Action):
    def name(self) -> Text:
        return "action_set_hotel_flow"

    def run(self, dispatcher, tracker, domain) -> List[EventType]:
        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        tenant_id = metadata.get("tenant_id")
        client_id = metadata.get("client_id")
        
        print("DEBUG CLIENT_ID =", client_id)
        print("DEBUG TENANT_ID =", tenant_id)
        print("DEBUG CHANNEL =", channel)
        
        return [
            SlotSet("active_flow", "hotel"),
            SlotSet("generic_id", "GEN_HOTEL"),
            SlotSet("client_id", client_id),
            SlotSet("tenant_id", tenant_id),
            SlotSet("channel", channel),
        ]


# ---------------------------------------------------------
# SEARCH HOTELS (GLOBAL DATES)
# ---------------------------------------------------------
class ActionSearchHotels(Action):
    def name(self) -> Text:
        return "action_search_hotels"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain) -> List[EventType]:

        tenant_id = tracker.get_slot("tenant_id")
        generic_id = tracker.get_slot("generic_id")

        destination_city = (tracker.get_slot("destination_city") or "").upper()
        start_date = tracker.get_slot("start_date")
        end_date = tracker.get_slot("end_date")

        guests_raw = tracker.get_slot("numeric_value")
        try:
            guests = int(guests_raw) if guests_raw else 1
        except:
            guests = 1

        rows = fetch_sheet_rows(
            tenant_id=tenant_id,
            generic_id=generic_id,
            filters={"city": destination_city}
        )

        hotels = [r["data_json"] for r in rows]

        if not hotels:
            dispatcher.utter_message(response="utter_no_hotels_found")
            return [
                SlotSet("hotel_list", []),
                SlotSet("hotel_page", 0),
            ]

        page_size = 3
        first_page = hotels[:page_size]

        buttons = [
            {
                "title": f"{h['hotel_name']} | {h.get('rating','-')}⭐",
                "payload": f"HOTEL {h['hotel_id']}",
            }
            for h in first_page
        ]

        if len(hotels) > page_size:
            buttons.append({"title": "Show More Hotels", "payload": "/hotel_show_more"})

        dispatcher.utter_message(
            text="✨ Here are some good hotel options:",
            buttons=buttons,
        )

        return [
            SlotSet("hotel_list", hotels),
            SlotSet("hotel_page", 1),
        ]


# ---------------------------------------------------------
# SHOW MORE HOTELS
# ---------------------------------------------------------
class ActionShowMoreHotels(Action):
    def name(self) -> Text:
        return "action_show_more_hotels"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain) -> List[EventType]:

        hotels = tracker.get_slot("hotel_list") or []
        if not hotels:
            dispatcher.utter_message(text="No more hotels stored. Please start a new search.")
            return []

        page_size = 3
        page = int(tracker.get_slot("hotel_page") or 0)

        start = page * page_size
        end = start + page_size
        more_hotels = hotels[start:end]

        if not more_hotels:
            dispatcher.utter_message(response="utter_all_options_shown")
            return []

        buttons = [
            {
                "title": f"{h['hotel_name']} | {h.get('rating','-')}⭐",
                "payload": f"HOTEL {h['hotel_id']}",
            }
            for h in more_hotels
        ]

        if end < len(hotels):
            buttons.append({"title": "Show More Hotels", "payload": "/hotel_show_more"})
        else:
            buttons.append({
                        "title": "Start New Search",
                        "payload": "/hotel_inquiry"
                    })


        dispatcher.utter_message(text="Here are some more hotels:", buttons=buttons)

        return [SlotSet("hotel_page", page + 1)]



# ---------------------------------------------------------
# SELECT HOTEL
# ---------------------------------------------------------
class ActionSelectHotel(Action):
    def name(self) -> Text:
        return "action_select_hotel"

    def run(self, dispatcher, tracker, domain) -> List[EventType]:

        text = tracker.latest_message.get("text", "")
        hotel_id = text.replace("HOTEL", "").strip()

        hotel_list = tracker.get_slot("hotel_list") or []

        selected = next((h for h in hotel_list if str(h["hotel_id"]) == str(hotel_id)), None)

        if not selected:
            dispatcher.utter_message(text="Invalid hotel selected.")
            return [UserUtteranceReverted()]

        raw_room_types = selected.get("room_types", "[]")

        try:
            room_types = json.loads(raw_room_types)
        except Exception:
            room_types = []

        buttons = [
            {
                "title": f"{r.get('type')} | {r.get('price')} {selected.get('currency','USD')}",
                "payload": f"ROOM {r.get('type')}",
            }
            for r in room_types
        ]

        dispatcher.utter_message(
            text=f"🏨 *{selected.get('hotel_name')}*\nSelect a room:",
            buttons=buttons,
        )

        return [
            SlotSet("hotel_id", selected.get("hotel_id")),
            SlotSet("selected_hotel", selected),
        ]


# ---------------------------------------------------------
# SELECT ROOM
# ---------------------------------------------------------
class ActionSelectRoom(Action):
    def name(self) -> Text:
        return "action_select_room"

    def run(self, dispatcher, tracker, domain) -> List[EventType]:

        text = tracker.latest_message.get("text", "")
        room_type = text.split("|")[0].replace("ROOM", "").strip()

        hotel = tracker.get_slot("selected_hotel") or {}

        raw_room_types = hotel.get("room_types", "[]")

        if isinstance(raw_room_types, str):
            try:
                room_types = json.loads(raw_room_types)
            except Exception:
                room_types = []
        else:
            room_types = raw_room_types

        matched = next(
            (r for r in room_types if r.get("type", "").lower() == room_type.lower()),
            None
        )

        if not matched:
            dispatcher.utter_message(text="Invalid room type.")
            return [UserUtteranceReverted()]

        # 🧠 ROOM CAPACITY RULES
        room_name = matched["type"].lower()
        if room_name == "deluxe":
            max_guests = 2
        elif room_name == "premium":
            max_guests = 4
        else:
            max_guests = 2  # safe default

        base_price = float(matched["price"])

        dispatcher.utter_message(
            text=(
                f"🛏 Room selected: *{matched['type']}*\n"
                f"👥 Max guests allowed: {max_guests}\n"
                f"💵 Base price (1 guest): {base_price} {hotel.get('currency','USD')}"
            )
        )

        return [
            SlotSet("room_type", matched["type"]),
            SlotSet("room_price", base_price),       
            SlotSet("room_max_guests", max_guests),  
        ]


# ---------------------------------------------------------
# BOOKING SUMMARY
# ---------------------------------------------------------
class ActionPrepareBookingSummary(Action):
    def name(self) -> Text:
        return "action_prepare_booking_summary"

    def run(self, dispatcher, tracker, domain) -> List[EventType]:

        hotel = tracker.get_slot("selected_hotel") or {}
        guests = int(tracker.get_slot("numeric_value") or 1)

        room_type = tracker.get_slot("room_type")
        base_price = float(tracker.get_slot("room_price") or 0)
        max_guests = int(tracker.get_slot("room_max_guests") or 1)

        # 🚫 Enforce room capacity
        if guests > max_guests:
            dispatcher.utter_message(
                text=(
                    f"⚠️ *Room capacity exceeded!*\n"
                    f"The selected *{room_type}* room allows up to {max_guests} guests only.\n\n"
                    f"Please choose another room."
                )
            )

            # 🔁 Re-show room options
            raw_room_types = hotel.get("room_types", "[]")
            if isinstance(raw_room_types, str):
                try:
                    room_types = json.loads(raw_room_types)
                except Exception:
                    room_types = []
            else:
                room_types = raw_room_types

            msg = "🛏 *Available Rooms*\n\n"
            buttons = []

            for r in room_types:
                room = r.get("type")
                price = r.get("price")
                msg += f"• {room} — {price} {hotel.get('currency','USD')}\n"
                buttons.append({
                    "title": f"{room} – {price} {hotel.get('currency','USD')}",
                    "payload": f"ROOM {room}"
                })

            dispatcher.utter_message(text=msg, buttons=buttons)
            return []

        # 🧮 Calculate nights
        checkin_str = tracker.get_slot("start_date")
        checkout_str = tracker.get_slot("end_date")

        checkin = datetime.strptime(checkin_str, "%Y-%m-%d")
        checkout = datetime.strptime(checkout_str, "%Y-%m-%d")

        nights = max(1, (checkout - checkin).days)

        # 👥 Guest multiplier
        if guests == 1:
            multiplier = 1.0
        elif guests == 2:
            multiplier = 1.3
        elif guests == 3:
            multiplier = 1.6
        else:  # 4 guests
            multiplier = 1.9

        # 💰 Final price
        total_price = round(base_price * nights * multiplier, 2)

        msg = (
            f"📄 *Booking Summary*\n"
            f"🏨 Hotel: {hotel.get('hotel_name')}\n"
            f"🛏 Room: {room_type}\n"
            f"👥 Guests: {guests}\n"
            f"🌙 Nights: {nights}\n"
            f"💵 Total Price: {total_price} {hotel.get('currency','USD')}\n"
            f"📅 {checkin_str} → {checkout_str}\n\n"
            f"Confirm booking?"
        )

        dispatcher.utter_message(
            text=msg,
            buttons=[
                {"title": "✔ Confirm", "payload": "CONFIRM"},
                {"title": "✖ Cancel", "payload": "CANCEL"},
            ],
        )

        return [
            SlotSet("room_price", total_price),
        ]


# ---------------------------------------------------------
# CONFIRM BOOKING — BACKEND ONLY
# ---------------------------------------------------------
class ActionConfirmHotelBooking(Action):

    def name(self) -> Text:
        return "action_confirm_hotel_booking"

    def run(self, dispatcher, tracker, domain):

        if tracker.get_slot("requested_slot") is not None:
            return []

        booking_id = str(uuid.uuid4())
        selected_hotel = tracker.get_slot("selected_hotel") or {}

        guests = int(tracker.get_slot("numeric_value") or 1)
        final_price = float(tracker.get_slot("room_price") or 0)

        amenities = selected_hotel.get("amenities") or []
        room_types_raw = selected_hotel.get("room_types") or "[]"

        try:
            room_types = json.loads(room_types_raw) if isinstance(room_types_raw, str) else room_types_raw
        except Exception:
            room_types = []

        payload = {
            "booking_id": booking_id,
            "hotel_id": selected_hotel.get("hotel_id"),
            "hotel_name": selected_hotel.get("hotel_name"),
            "city": tracker.get_slot("destination_city"),
            "rating": selected_hotel.get("rating"),
            "neighborhood": selected_hotel.get("neighborhood"),
            "amenities": amenities,
            "room_types": room_types,
            "selected_room": tracker.get_slot("room_type"),
            "checkin_date": tracker.get_slot("start_date"),
            "checkout_date": tracker.get_slot("end_date"),
            "guests": guests,
            "booking_price": final_price,
            "partner_price": selected_hotel.get("partner_price"),
            "currency": selected_hotel.get("currency") or "INR",
            "customer_name": tracker.get_slot("customer_name") or "Guest",
            "customer_email": tracker.get_slot("customer_email") or "guest@example.com",
            "customer_phone": tracker.get_slot("customer_phone") or "NA",
            "booked_at": datetime.utcnow().isoformat(),
            "status": "confirmed",
        }

        final_payload = payload
        
        try:
            client_id = tracker.get_slot("client_id")

            url = (
                f"{BACKEND_BASE_URL}/report/submit/"
                f"{client_id}/10d3fe14-e9a9-4eab-98d3-2a0bcd92c1f4"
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
            dispatcher.utter_message("❌ Booking failed. Please try again.")
            return []

        final_message = f"""
        🏨 HOTEL BOOKING CONFIRMED

        ━━━━━━━━━━━━━━━━━━━━━━━━━━

        • Hotel: {payload['hotel_name']}
        • City: {payload['city']}
        • Room: {payload['selected_room']}
        • Guests: {payload['guests']}
        • Check-in: {payload['checkin_date']}
        • Check-out: {payload['checkout_date']}
        • Total Price: {payload['currency']} {payload['booking_price']}

        Your booking is successfully confirmed 😊

        ━━━━━━━━━━━━━━━━━━━━━━━━━━

        🛡 Would you like to add travel insurance?
        """

        dispatcher.utter_message(
            text=final_message.strip(),
            buttons=[
                {"title": "Yes – Add Insurance", "payload": "/ask_insurance"},
                {"title": "No Thanks", "payload": "/decline_insurance"}
            ]
        )

        return [
            SlotSet("booking_id", booking_id),
            SlotSet("linked_booking_id", booking_id),
            SlotSet("linked_booking_type", "hotel"),
            SlotSet("hotel_booking_data", payload),
             SlotSet("tenant_id", tracker.get_slot("tenant_id")),
            SlotSet("generic_id", "GEN_INSURANCE"),
            SlotSet("active_flow", "insurance"),
        ]




# ---------------------------------------------------------
# CANCEL BOOKING
# ---------------------------------------------------------
class ActionCancelHotelBooking(Action):
    def name(self) -> Text:
        return "action_cancel_hotel_booking"

    def run(self, dispatcher, tracker, domain) -> List[EventType]:

        dispatcher.utter_message(text="❌ Hotel booking cancelled.")

        return [
            # 🧹 Clear hotel workspace
            SlotSet("active_flow", None),
            SlotSet("destination_city", None),
            SlotSet("start_date", None),
            SlotSet("end_date", None),
            SlotSet("numeric_value", None),
            SlotSet("hotel_list", None),
            SlotSet("hotel_page", 0),
            SlotSet("hotel_id", None),
            SlotSet("selected_hotel", None),
            SlotSet("room_type", None),
            SlotSet("room_price", None),
            SlotSet("room_max_guests", None),

            # 🧼 Clear any partial booking state
            SlotSet("booking_id", None),
            SlotSet("linked_booking_id", None),
            SlotSet("linked_booking_type", None),
            SlotSet("hotel_booking_data", None),
            SlotSet("generic_id", None),
            SlotSet("tenant_id", None),
            
        ]


