from typing import Text
from datetime import datetime
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

from Central_Gateway.utils.db_queries import fetch_booking_by_pnr


def format_time(value):
    if not value:
        return "N/A"
    try:
        return datetime.fromtimestamp(int(value) / 1000).strftime("%d %b %Y, %I:%M %p")
    except Exception:
        return str(value)


class ActionSetAlertsFlow(Action):
    def name(self) -> Text:
        return "action_set_alerts_flow"

    def run(self, dispatcher, tracker, domain):
        metadata = tracker.latest_message.get("metadata", {})
        client_id = metadata.get("client_id")
        return [
            SlotSet("active_flow", "alerts"),
            SlotSet("generic_id", "GEN_FLIGHT_ALERTS"),
            SlotSet("client_id", client_id),
        ]


class ActionFetchTravelAlerts(Action):

    def name(self) -> Text:
        return "action_fetch_travel_alerts"

    async def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        pnr = tracker.get_slot("pnr")
        client_id = tracker.get_slot("client_id")

        try:
            client_id = int(client_id)
        except Exception:
            dispatcher.utter_message("Invalid client session. Please try again.")
            return []

        booking = await fetch_booking_by_pnr(client_id, pnr)

        if not booking:
            dispatcher.utter_message("❌ No booking found for this PNR.")
            return [
                SlotSet("pnr", None),
                SlotSet("active_flow", None),
                SlotSet("generic_id", None),
            ]

        flight = booking.get("flight", {})
        journey = booking.get("journey", {})

        flight_number = flight.get("flight_number", "N/A")

        status = "ON_TIME"
        severity = "LOW"
        message = "All systems normal."

        if "DEL" in flight_number:
            status = "DELAYED"
            severity = "MEDIUM"
            message = "Flight delayed due to operational reasons."

        elif "CAN" in flight_number:
            status = "CANCELLED"
            severity = "HIGH"
            message = "Flight cancelled. Please contact airline support."

        text = (
            f"✈️ Flight: {flight_number}\n"
            f"🌍 Route: {journey.get('from', 'N/A')} → {journey.get('to', 'N/A')}\n"
            f"🕒 Departure: {format_time(journey.get('departure'))}\n"
            f"🛬 Arrival: {format_time(journey.get('arrival'))}\n"
            f"📊 Status: {status}\n"
            f"⚠️ Severity: {severity}\n"
            f"ℹ️ Update: {message}"
        )

        final_text = text.strip()

        if len(final_text) > 600:
            final_text = final_text[:600] + "..."

        dispatcher.utter_message(text=final_text)

        dispatcher.utter_message(
            text="What would you like to do next?",
            buttons=[
                {
                    "title": "🏠 Main Menu",
                    "payload": "/greet"
                }
            ]
        )

        return [
            SlotSet("pnr", None),
            SlotSet("active_flow", None),
            SlotSet("generic_id", None),
        ]
