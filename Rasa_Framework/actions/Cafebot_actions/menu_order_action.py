from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

import uuid
import datetime
import requests
from typing import Any, Dict, List, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet, FollowupAction

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8000"


# =========================================================
# HELPER FUNCTION
# =========================================================
def extract_menu_item_id(text: str):

    if not text:
        return None

    parts = text.upper().split()

    for part in parts:
        if part.startswith("CP"):
            return part

    return None


# =========================================================
# SET ORDER FLOW
# =========================================================
class ActionSetOrderFlow(Action):

    def name(self) -> Text:
        return "action_set_order_flow"

    def run(self, dispatcher, tracker, domain):

        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")

        return [
            SlotSet("active_flow", "order"),
            SlotSet("generic_id", "GEN_CAFE_MENU_ORDER"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]


# =========================================================
# FETCH MENU FROM SHEET
# =========================================================
class ActionFetchMenu(Action):

    def name(self) -> Text:
        return "action_fetch_menu"

    def run(self, dispatcher, tracker, domain):

        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        menu = []

        for r in rows:
            data = r.get("data_json", {})
            if data.get("available", True):
                menu.append(data)

        if not menu:
            dispatcher.utter_message("Sorry, menu is currently unavailable.")
            return []

        return [SlotSet("menu_snapshot", menu)]


# =========================================================
# SHOW MENU WITH BUTTONS
# =========================================================
class ActionShowMenu(Action):

    def name(self):
        return "action_show_menu"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        menu = tracker.get_slot("menu_snapshot") or []

        if not menu:
            dispatcher.utter_message("Menu is currently unavailable.")
            return []

        text_lines = [
            "🍽 **Welcome to CafeMasala Menu!**",
            "Tap on any item below to add it to your cart 👇\n"
        ]

        buttons = []

        for item in menu:
            text_lines.append(f"• **{item['name']}** — ₹{item['price']}")

            buttons.append({
                "title": f"➕ {item['name']}",
                "payload": f"SELECT {item['id']}"
            })

        text_lines.append("\n🛒 You can say *show cart* anytime to review your order.")

        dispatcher.utter_message(
            text="\n".join(text_lines),
            buttons=buttons
        )

        return []


# =========================================================
# CAPTURE ITEM SELECTION
# =========================================================
class ActionCaptureCafeSelection(Action):

    def name(self):
        return "action_capture_cafe_selection"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")

        item_id = extract_menu_item_id(user_text)

        if not item_id:
            dispatcher.utter_message("Please select a valid menu item.")
            return []

        menu = tracker.get_slot("menu_snapshot") or []

        selected = next(
            (m for m in menu if str(m.get("id")).upper() == item_id),
            None
        )

        if not selected:
            dispatcher.utter_message("Selected item not found in menu.")
            return []

        dispatcher.utter_message(
            text=f"🥳 Great choice! **{selected.get('name')}**"
        )

        return [
            SlotSet("item_id", selected.get("id")),
            SlotSet("item_name", selected.get("name")),
            SlotSet("item_price", selected.get("price"))
        ]


# =========================================================
# ADD ITEM TO CART
# =========================================================
class ActionAddToCart(Action):

    def name(self):
        return "action_add_to_cart"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        item_id = tracker.get_slot("item_id")
        qty = int(tracker.get_slot("quantity") or 1)

        menu = tracker.get_slot("menu_snapshot") or []
        cart = tracker.get_slot("cart_items") or []

        selected_item = None

        for m in menu:
            if item_id and str(m.get("id")).lower() == str(item_id).lower():
                selected_item = m
                break
        
        if not selected_item:
            dispatcher.utter_message("❌ Item not found in menu. Please choose from the menu.")
            return []

        price = float(selected_item["price"])
        total_price = round(price * qty, 2)

        cart.append({
            "id": selected_item["id"],
            "name": selected_item["name"],
            "qty": qty,
            "price": price,
            "total_price": total_price,
        })

        dispatcher.utter_message(
            text=f"✅ Added **{selected_item['name']} x {qty}** to your cart.",
            buttons=[
                {"title": "🛒 View Cart", "payload": "/view_cart"},
                {"title": "🍽 Add More Items", "payload": "/browse_menu"},
                {"title": "➡ Checkout", "payload": "/checkout"}
            ]
        )

        return [
            SlotSet("cart_items", cart),
            SlotSet("item_id", None),
            SlotSet("item_name", None),
            SlotSet("quantity", None)
        ]


# =========================================================
# SHOW CART
# =========================================================
class ActionShowCart(Action):

    def name(self) -> Text:
        return "action_show_cart"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        cart = tracker.get_slot("cart_items") or []

        if not cart:
            dispatcher.utter_message(
                "🛒 Your cart is currently empty.",
                buttons=[
                    {"title": "🍽 Show Menu", "payload": "/browse_menu"}
                ]
            )
            return []

        subtotal = round(sum(i["total_price"] for i in cart), 2)

        message = "🛒 **Your Order Summary:**\n\n"

        for c in cart:
            message += f"• {c['name']}  × {c['qty']}  → ₹{c['total_price']}\n"

        message += f"\n💰 **Subtotal:** ₹{subtotal}\n\n"
        message += "What would you like to do next?"

        dispatcher.utter_message(
            message,
            buttons=[
                {"title": "➕ Add More Items", "payload": "/browse_menu"},
                {"title": "➡ Proceed to Checkout", "payload": "/checkout"},
                {"title": "❌ Cancel Order", "payload": "/cancel"}
            ]
        )

        return [SlotSet("subtotal", subtotal)]


# =========================================================
# START CHECKOUT
# =========================================================
class ActionStartCheckout(Action):

    def name(self) -> Text:
        return "action_start_checkout"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        cart = tracker.get_slot("cart_items") or []

        if not cart:
            dispatcher.utter_message(
                "Your cart is empty. Please add items before checkout.",
                buttons=[
                    {"title": "🍽 Show Menu", "payload": "/browse_menu"}
                ]
            )
            return []

        dispatcher.utter_message(
            "Great! Let’s complete your order 😊\n\nI’ll need a few details to proceed."
        )

        return []


# =========================================================
# PLACE ORDER
# =========================================================
class ActionPlaceOrder(Action):

    def name(self):
        return "action_place_order"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain):

        cart = tracker.get_slot("cart_items") or []

        if not cart:
            dispatcher.utter_message("Cart is empty. Cannot place order.")
            return []

        subtotal = round(sum(i["price"] * i["qty"] for i in cart), 2)
        total = subtotal

        order_id = str(uuid.uuid4())

        payload = {
            "order_id": order_id,
            "channel": tracker.get_slot("channel"),

            "customer_name": tracker.get_slot("customer_name"),
            "customer_phone": tracker.get_slot("customer_phone"),
            "customer_email": tracker.get_slot("customer_email"),

            "items": cart,

            "subtotal": subtotal,
            "total": total,

            "pickup_or_dinein": tracker.get_slot("pickup_or_dinein"),
            "notes": tracker.get_slot("order_notes"),

            "order_status": "confirmed",
            "payment_status": "pending",

            "created_at": datetime.datetime.utcnow().isoformat(),

            "meta": {
                "channel": tracker.get_slot("channel"),
                "source": "rasa",
                "flow": "cafe_order"
            }
        }

        final_payload = {"fields": payload}

        try:
            requests.post(
                f"{BACKEND_BASE_URL}/reports",
                json={
                    "client_id": tracker.get_slot("client_id"),
                    "generic_id": tracker.get_slot("generic_id"),
                    "report_data": final_payload
                },
                timeout=15
            )

        except Exception:
            dispatcher.utter_message("⚠️ Unable to complete your order right now.")
            return []

        dispatcher.utter_message(
            text=(
                f"🎉 **Order Confirmed Successfully!**\n\n"
                f"🧾 Order ID: {order_id}\n"
                f"💰 Total Amount: ₹{total}\n\n"
                f"Thank you, {tracker.get_slot('customer_name')}! 😊\n\n"
                "🍽️ Your delicious food is now being prepared."
            )
        )

        return [
            SlotSet("order_id", order_id),
            SlotSet("active_flow", None),
            SlotSet("cart_items", []),
            SlotSet("menu_snapshot", [])
        ]
