from typing import Dict, Text, Any
from datetime import datetime
import re

from rasa_sdk import FormValidationAction
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict
from rasa_sdk import Tracker


class ValidateCateringDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_catering_details_form"

    # =========================================================
    # 🧮 Validate Party Size (numeric_value)
    # =========================================================
    async def validate_numeric_value(
        self,
        value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict
    ) -> Dict[Text, Any]:

        try:
            n = int(value)

            if n <= 0:
                dispatcher.utter_message(
                    "❌ Number of guests must be greater than 0."
                )
                return {"numeric_value": None}

            if n > 2000:
                dispatcher.utter_message(
                    "❌ Maximum allowed guests is 2000."
                )
                return {"numeric_value": None}

            return {"numeric_value": n}

        except Exception:
            dispatcher.utter_message(
                "❌ Please enter a valid number of guests (e.g. 50)."
            )
            return {"numeric_value": None}


    # =========================================================
    # 📅 Validate Event Date (start_date slot)
    # =========================================================
    async def validate_start_date(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:

        try:
            event_date = datetime.strptime(value, "%Y-%m-%d").date()

            today = datetime.utcnow().date()

            if event_date < today:
                dispatcher.utter_message(
                    "❌ Event date cannot be in the past."
                )
                return {"start_date": None}

            return {"start_date": value}

        except Exception:
            dispatcher.utter_message(
                "❌ Please enter date in YYYY-MM-DD format (e.g. 2026-02-25)."
            )
            return {"start_date": None}


    # =========================================================
    # ⏰ Validate Delivery Time (STRICT 24-Hour Format)
    # =========================================================
    async def validate_delivery_time(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:

        try:
            time_value = str(value).strip()

            # STRICT 24-hour format HH:MM
            pattern = r"^(?:[01]\d|2[0-3]):[0-5]\d$"

            if re.match(pattern, time_value):
                return {"delivery_time": time_value}

            dispatcher.utter_message(
                "❌ Please enter time in 24-hour format like 18:30 or 09:15"
            )

            return {"delivery_time": None}

        except Exception:
            dispatcher.utter_message(
                "❌ Invalid time format. Please enter like 19:30"
            )
            return {"delivery_time": None}


class ValidateCateringCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_catering_customer_details_form"

    # ======================================================
    # 🧑 CUSTOMER NAME VALIDATION
    # ======================================================
    def validate_customer_name(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict
    ) -> Dict[Text, Any]:

        name = str(slot_value).strip()

        # Only letters and spaces allowed
        if len(name) < 2 or not name.replace(" ", "").isalpha():
            dispatcher.utter_message(
                text="👤 Please enter a valid name (letters only, no numbers or symbols)."
            )
            return {"customer_name": None}

        return {"customer_name": name.title()}

    # ======================================================
    # 📞 CUSTOMER PHONE VALIDATION
    # ======================================================
    def validate_customer_phone(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict
    ) -> Dict[Text, Any]:

        phone = str(slot_value).strip()

        # Remove spaces and dashes
        phone = phone.replace(" ", "").replace("-", "")

        # Allow optional + at start with 10 to 13 digits
        pattern = r"^\+?[0-9]{10,13}$"

        if not re.match(pattern, phone):
            dispatcher.utter_message(
                text="📞 Please enter a valid phone number (10–13 digits, country code allowed)."
            )
            return {"customer_phone": None}

        return {"customer_phone": phone}

    # ======================================================
    # 📧 CUSTOMER EMAIL VALIDATION
    # ======================================================
    def validate_customer_email(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict
    ) -> Dict[Text, Any]:

        email = str(slot_value).strip().lower()

        # Basic sanity checks
        if " " in email:
            dispatcher.utter_message(
                text="📧 Email address cannot contain spaces."
            )
            return {"customer_email": None}

        if "@" not in email or "." not in email:
            dispatcher.utter_message(
                text="📧 Please enter a valid email address (example: user@example.com)."
            )
            return {"customer_email": None}

        if len(email) > 254:
            dispatcher.utter_message(
                text="📧 Email address is too long. Please enter a valid email."
            )
            return {"customer_email": None}

        # Strict email regex validation
        pattern = r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$"

        if not re.match(pattern, email):
            dispatcher.utter_message(
                text="📧 Please enter a valid email address (example: user@example.com)."
            )
            return {"customer_email": None}

        return {"customer_email": email}