# actions/visa_validation.py

from typing import Any, Dict, Text
from rasa_sdk import Tracker
from rasa_sdk.types import DomainDict
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction
import re


class ValidateVisaForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_visa_form"

    # -------------------------------------------------------------
    # 1) NATIONALITY VALIDATION
    # -------------------------------------------------------------
    def validate_nationality(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        nationality = value.strip()

        # Strong alphabet validation
        if not nationality.replace(" ", "").isalpha():
            dispatcher.utter_message(
                text="🌍 Please enter a valid nationality (example: Indian, American)."
            )
            return {"nationality": None}

        if len(nationality) < 2:
            dispatcher.utter_message(
                text="🌍 Please enter a valid nationality."
            )
            return {"nationality": None}

        return {"nationality": nationality.title()}

    # -------------------------------------------------------------
    # 2) DESTINATION COUNTRY VALIDATION
    # -------------------------------------------------------------
    def validate_destination_country(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        country = value.strip()

        # Strong alphabet validation
        if not country.replace(" ", "").isalpha():
            dispatcher.utter_message(
                text="🏳️ Please enter a valid destination country."
            )
            return {"destination_country": None}

        if len(country) < 2:
            dispatcher.utter_message(
                text="🏳️ Please enter a valid destination country."
            )
            return {"destination_country": None}

        return {"destination_country": country.title()}

    # -------------------------------------------------------------
    # 3) DESTINATION CITY VALIDATION (GLOBAL SLOT)
    # -------------------------------------------------------------
    def validate_destination_city(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        city = value.strip()

        # Global strong validation for city name
        if not city.replace(" ", "").isalpha():
            dispatcher.utter_message(
                text="📍 Please enter a valid destination city name."
            )
            return {"destination_city": None}

        if len(city) < 2:
            dispatcher.utter_message(
                text="📍 Please enter a valid destination city."
            )
            return {"destination_city": None}

        return {"destination_city": city.title()}

    # -------------------------------------------------------------
    # 4) SERVICE LEVEL VALIDATION
    # -------------------------------------------------------------
    def validate_service_level(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        allowed = ["document_review", "express_service", "full_service"]

        service = value.strip().lower()

        # Case insensitive validation
        if service not in allowed:
            dispatcher.utter_message(
                text="⚠️ Please select a valid visa service option."
            )
            return {"service_level": None}

        return {"service_level": service}


class ValidateVisaCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_visa_customer_details_form"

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