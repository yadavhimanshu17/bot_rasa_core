
from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet
import requests
import uuid
import datetime

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8001"


# =========================================================
# 1️⃣ FETCH INSURANCE PLANS
# =========================================================
class ActionFetchInsurancePlans(Action):

    def name(self) -> Text:
        return "action_fetch_insurance_plans"

    def run(self, dispatcher, tracker, domain):
        plan_type = tracker.get_slot("linked_booking_type") or "hotel"

        tenant_id = tracker.get_slot("tenant_id")
        generic_id = tracker.get_slot("generic_id")
        channel = tracker.latest_message.get("metadata", {}).get("client_channel")


        rows = fetch_sheet_rows(
            tenant_id=tenant_id,
            generic_id=generic_id,
            filters={"plan_type": plan_type.lower()},
        )

        if not rows:
            dispatcher.utter_message("❌ No insurance plans available.")
            return []

        plans = [r["data_json"] for r in rows]

        msg = "🛡 *Available Insurance Plans*\n\n"
        buttons = []
        for p in plans:
            msg += f"• {p['plan_name']} — ₹{p['base_price']}\n"
            buttons.append({
                "title": f"{p['plan_name']} – ₹{p['base_price']}",
                "payload": f"PLAN {p['plan_id']}"
            })

        dispatcher.utter_message(text=msg, buttons=buttons)
        return [SlotSet("insurance_plans", plans),
                SlotSet("channel", channel)]



class ActionStoreSelectedPlan(Action):
    def name(self) -> Text:
        return "action_store_selected_plan"

    def run(self, dispatcher, tracker, domain):
        text = (tracker.latest_message.get("text") or "").strip().upper()

        if text.startswith("PLAN "):
            plan_id = text.replace("PLAN ", "", 1).strip()
            return [SlotSet("plan_id", plan_id)]

        return []


# =========================================================
# 2️⃣ MEDICAL VALIDATION
# =========================================================
class ActionValidateMedical(Action):

    def name(self) -> Text:
        return "action_validate_medical"

    def run(self, dispatcher, tracker, domain):

        plans = tracker.get_slot("insurance_plans") or []

        text = (tracker.latest_message.get("text") or "").strip()
        stored_plan = tracker.get_slot("plan_id")

        # 🧹 Clean Meta / Instagram payload
        if text.startswith("/") and "pre_existing_conditions" in text:
            try:
                inside = text.split("{", 1)[1].rstrip("}")
                key, val = inside.split(":")
                text = val.strip().strip('"')
            except:
                pass

        # 🧬 Capture condition directly from UI click
        conditions = tracker.get_slot("pre_existing_conditions") or []
        if text and not text.startswith("PLAN") and text.lower() not in ["no", "none"]:
            conditions = [text]

        if text.startswith("PLAN"):
            plan_id = text.replace("PLAN", "").strip()
        elif stored_plan:
            plan_id = stored_plan
        else:
            dispatcher.utter_message("❌ No insurance plan selected.")
            return []

        try:
            age = int(tracker.get_slot("numeric_value") or 30)
        except:
            age = 30

        selected = next((p for p in plans if str(p.get("plan_id")) == str(plan_id)), None)

        if not selected:
            dispatcher.utter_message("❌ Invalid insurance plan.")
            return []

        # Normalize for display
        condition_text = ", ".join(conditions) if conditions else "None"
        waiver_required = len(conditions) > 0

        if waiver_required:
            dispatcher.utter_message(
                text=(
                    f"🧬 *Medical info received:* {condition_text}\n"
                    f"⚠️ A medical waiver is required for this condition."
                )
            )
        else:
            dispatcher.utter_message(
                text="🧬 *Medical info received:* None\n"
                     "✅ You are eligible for standard coverage."
            )

        return [
            SlotSet("pre_existing_conditions", conditions),
            SlotSet("plan_id", plan_id),
            SlotSet("base_price", float(selected.get("base_price", 0))),
            SlotSet("waiver_selected", waiver_required),
            SlotSet(
                "medical_message",
                "Medical waiver required." if waiver_required else "Eligible for standard coverage."
            ),
            SlotSet("waiver_price", 0),
            SlotSet("special_price", 0),
        ]



# =========================================================
# 3️⃣ APPLY WAIVER
# =========================================================
class ActionApplyWaiver(Action):
    def name(self): return "action_apply_waiver"

    def run(self, dispatcher, tracker, domain):
        selected = tracker.get_slot("waiver_selected")
        plans = tracker.get_slot("insurance_plans")
        plan_id = tracker.get_slot("plan_id")

        selected_plan = next(p for p in plans if p["plan_id"] == plan_id)
        price = float(selected_plan.get("waiver_price", 0)) if selected else 0

        return [
            SlotSet("waiver_selected", selected),
            SlotSet("waiver_price", price)
        ]



# =========================================================
# 4️⃣ APPLY SPECIAL
# =========================================================
class ActionApplySpecial(Action):
    def name(self): return "action_apply_special"

    def run(self, dispatcher, tracker, domain):
        selected = tracker.get_slot("special_selected")
        plans = tracker.get_slot("insurance_plans")
        plan_id = tracker.get_slot("plan_id")

        selected_plan = next(p for p in plans if p["plan_id"] == plan_id)
        price = float(selected_plan.get("special_price", 0)) if selected else 0

        return [
            SlotSet("special_selected", selected),
            SlotSet("special_price", price)
        ]



# =========================================================
# 5️⃣ INSURANCE SUMMARY
# =========================================================
class ActionShowInsuranceSummary(Action):

    def name(self): return "action_show_insurance_summary"

    def run(self, dispatcher, tracker, domain):
        base = float(tracker.get_slot("base_price") or 0)
        waiver = float(tracker.get_slot("waiver_price") or 0)
        special = float(tracker.get_slot("special_price") or 0)

        final_price = base + waiver + special

        msg = (
            f"🛡 *Insurance Summary*\n"
            f"Plan: {tracker.get_slot('plan_id')}\n"
            f"Base: ₹{base}\n"
            f"Waiver: ₹{waiver}\n"
            f"Special: ₹{special}\n"
            f"Total: ₹{final_price}"
        )

        dispatcher.utter_message(
            text=msg,
            buttons=[
                {"title": "✔ Confirm", "payload": "/confirm_insurance_purchase"},
                {"title": "❌ Cancel", "payload": "/decline_insurance"},
            ],
        )

        return [SlotSet("final_price", final_price)]



# =========================================================
# 6️⃣ FINALIZE INSURANCE
# =========================================================
class ActionFinalizeInsurance(Action):

    def name(self) -> Text:
        return "action_finalize_insurance"

    def run(self, dispatcher, tracker, domain):

        policy_id = str(uuid.uuid4())

        plans = tracker.get_slot("insurance_plans") or []
        plan_id = tracker.get_slot("plan_id")
        selected_plan = next((p for p in plans if p["plan_id"] == plan_id), {})

        age_raw = tracker.get_slot("numeric_value")
        try:
            traveler_age = int(age_raw)
        except:
            traveler_age = 0

        payload = {
            "policy_id": policy_id,
            "plan_id": plan_id,
            "plan_name": selected_plan.get("plan_name"),
            "plan_type": selected_plan.get("plan_type"),
            "base_price": float(tracker.get_slot("base_price") or 0),
            "waiver_price": float(tracker.get_slot("waiver_price") or 0),
            "special_price": float(tracker.get_slot("special_price") or 0),
            "final_price": float(tracker.get_slot("final_price") or 0),
            "waiver_applied": bool(tracker.get_slot("waiver_selected")),
            "special_applied": bool(tracker.get_slot("special_selected")),
            "currency": selected_plan.get("currency") or "INR",
            "coverage_summary": selected_plan.get("coverage_summary") or {},
            "traveler_details": {
                "age": traveler_age,
                "conditions": tracker.get_slot("pre_existing_conditions") or [],
            },
            "customer_name": tracker.get_slot("customer_name"),
            "customer_email": tracker.get_slot("customer_email"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "linked_booking_type": tracker.get_slot("linked_booking_type"),
            "linked_booking_id": tracker.get_slot("linked_booking_id"),
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }

        final_payload = payload

        try:
            client_id = tracker.get_slot("client_id")

            url = (
                f"{BACKEND_BASE_URL}/report/submit/"
                f"{client_id}/b821c1dd-5522-491e-8329-f7db885c31cb"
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
            dispatcher.utter_message("❌ Unable to finalize insurance right now.")
            return []

        dispatcher.utter_message(
            text=(
                f"🛡 *Insurance Confirmed*\n"
                f"{payload['plan_name']}\n"
                f"Policy ID: {policy_id}\n"
                f"Amount Paid: ₹{payload['final_price']}"
            )
        )

        return [
            SlotSet("policy_id", policy_id),
            SlotSet("final_price", payload["final_price"]),
            SlotSet("insurance_booking_data", payload),
        ]



# =========================================================
# 7️⃣ SHOW FINAL BOOKING SUMMARY
# =========================================================
class ActionShowFinalBookingSummary(Action):

    def name(self) -> Text:
        return "action_show_final_booking_summary"

    def run(self, dispatcher, tracker, domain):

        hotel = tracker.get_slot("hotel_booking_data") or {}
        insurance = tracker.get_slot("insurance_booking_data") or {}

        total = (hotel.get("booking_price") or 0) + (insurance.get("final_price") or 0)

        dispatcher.utter_message(
            text=(
                "🎉 TRIP COMPLETED SUCCESSFULLY!\n\n"
                f"🏨 Hotel: {hotel.get('hotel_name')} — {hotel.get('city')}\n"
                f"🛏 Room: {hotel.get('selected_room')}\n"
                f"🛡 Insurance: {insurance.get('plan_name')}\n"
                f"💰 Total Paid: {total}\n\n"
                "Have a wonderful journey ✨\n\n"
                "If you'd like help with flights, visa, or anything else — I'm right here 😊"
            ),
            buttons=[
                {"title": "Back to Menu", "payload": "/greet"}
            ]
        )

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

            # 🧹 Clear insurance workspace
            SlotSet("insurance_plans", None),
            SlotSet("plan_id", None),
            SlotSet("pre_existing_conditions", None),
            SlotSet("base_price", None),
            SlotSet("waiver_price", None),
            SlotSet("special_price", None),
            SlotSet("final_price", None),
            SlotSet("waiver_selected", None),
            SlotSet("special_selected", None),

            # 🧹 Clear linking state
            SlotSet("linked_booking_type", None),
            SlotSet("linked_booking_id", None),
            SlotSet("generic_id", None),
            SlotSet("tenant_id", None),
        ]


class ActionHandleInsuranceDecline(Action):

    def name(self) -> Text:
        return "action_handle_insurance_decline"

    def run(self, dispatcher, tracker, domain):

        hotel = tracker.get_slot("hotel_booking_data") or {}

        if not hotel:
            dispatcher.utter_message(
                text="Your booking is already completed.",
                buttons=[
                    {"title": "Back to Menu", "payload": "/greet"}
                ]
            )
            return []

        dispatcher.utter_message(
            text=(
                "ℹ️ No problem! You chose not to add insurance.\n"
                "Your booking is still fully confirmed and safe.\n"
                "You can always add insurance later if you change your mind.\n\n"

                "🎉 HOTEL BOOKING CONFIRMED!\n\n"
                f"🏨 {hotel.get('hotel_name')} — {hotel.get('city')}\n"
                f"🛏 Room: {hotel.get('selected_room')}\n"
                f"👥 Guests: {hotel.get('guests')}\n"
                f"📅 {hotel.get('checkin_date')} → {hotel.get('checkout_date')}\n"
                f"💰 Total Paid: {hotel.get('currency')} {hotel.get('booking_price')}\n\n"

                "Thank you for booking with us 🙏"
            ),
            buttons=[
                {"title": "Back to Menu", "payload": "/greet"}
            ]
        )

        return [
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

            SlotSet("insurance_plans", None),
            SlotSet("plan_id", None),
            SlotSet("pre_existing_conditions", None),
            SlotSet("base_price", None),
            SlotSet("waiver_price", None),
            SlotSet("special_price", None),
            SlotSet("final_price", None),
            SlotSet("waiver_selected", None),
            SlotSet("special_selected", None),

            SlotSet("linked_booking_type", None),
            SlotSet("linked_booking_id", None),
            SlotSet("generic_id", None),
            SlotSet("tenant_id", None),
        ]
