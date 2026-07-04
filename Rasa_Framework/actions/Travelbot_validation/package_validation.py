# actions/package_validation.py

import re
from typing import Any, Dict, Text
from rasa_sdk import Tracker
from rasa_sdk.types import DomainDict
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction

from actions.utils.supabase_service import fetch_sheet_rows


# ============================================================
# 🟢 VALIDATION FOR PACKAGE DESTINATION FORM
# ============================================================

class ValidatePackageDestinationForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_package_destination_form"

    # ---------------------------------------------------------
    # VALIDATE DESTINATION CITY FOR PACKAGE SEARCH
    # ---------------------------------------------------------
    def validate_destination_city(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        city = str(value).strip()

        # Empty or too short
        if not city or len(city) < 2:
            dispatcher.utter_message(
                text="📍 Please enter a valid destination city to search packages."
            )
            return {"destination_city": None}

        # Only letters and spaces allowed
        if not re.match(r"^[a-zA-Z ]+$", city):
            dispatcher.utter_message(
                text="📍 City name should contain only letters (example: Mumbai, Singapore)."
            )
            return {"destination_city": None}

        formatted_city = city.title()

        # -------- BUSINESS VALIDATION --------
        # Check if packages exist for this city

        try:
            rows = fetch_sheet_rows(
                tenant_id=tracker.get_slot("tenant_id"),
                generic_id=tracker.get_slot("generic_id"),
                filters={
                    "destination": formatted_city
                }
            )
            if not rows:
                dispatcher.utter_message(
                    text=f"😕 Sorry, we currently don’t have any packages available for {formatted_city}.\n\nPlease try another destination."
                )
                return {"destination_city": None}

        except Exception:
            dispatcher.utter_message(
                text="⚠️ Unable to verify destination at the moment. Please try again."
            )
            return {"destination_city": None}

        return {"destination_city": formatted_city}


# ============================================================
# 🟢 VALIDATION FOR PACKAGE BOOKING FORM
# ============================================================

class ValidatePackageBookingForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_package_booking_form"

    # ---------------------------------------------------------
    # VALIDATE NUMBER OF TRAVELLERS
    # ---------------------------------------------------------
    def validate_numeric_value(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        try:
            travellers = int(str(value).strip())

        except Exception:
            dispatcher.utter_message(
                text="👥 Please enter a valid number of travellers (example: 2, 3, 4)."
            )
            return {"numeric_value": None}

        # Minimum travellers check
        if travellers < 1:
            dispatcher.utter_message(
                text="👥 Number of travellers must be at least 1."
            )
            return {"numeric_value": None}

        # Maximum limit check (business rule)
        if travellers > 20:
            dispatcher.utter_message(
                text="👥 Maximum 20 travellers allowed per booking."
            )
            return {"numeric_value": None}

        return {"numeric_value": travellers}
    

class ValidatePackageCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_package_customer_details_form"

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
