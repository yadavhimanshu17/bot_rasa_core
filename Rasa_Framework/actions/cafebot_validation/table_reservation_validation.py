from typing import Any, Text, Dict
import re
from rasa_sdk import Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict
from rasa_sdk.forms import FormValidationAction


class ValidateTableBookingForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_table_booking_form"

    # ---------------- PARTY SIZE (GLOBAL NUMERIC) ----------------
    def validate_numeric_value(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        try:
            party_size = int(value)
            if party_size < 1 or party_size > 20:
                raise ValueError
        except Exception:
            dispatcher.utter_message(
                text="⚠️ Invalid party size. Please enter a number between 1 and 20."
            )
            return {"numeric_value": None}

        return {"numeric_value": party_size}



class ValidateTableCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_table_customer_details_form"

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