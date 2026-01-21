# actions/flight_validation.py

from typing import Any, Text, Dict
from rasa_sdk import Tracker
from rasa_sdk.types import DomainDict
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction
from datetime import datetime
import re


# ---------------------------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------------------------

def is_valid_date(date_str: Text) -> bool:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except Exception:
        return False


def is_valid_airport_or_city(value: Text) -> bool:
    if not value:
        return False

    value = value.strip()

    if len(value) == 3 and re.match(r"^[A-Za-z]{3}$", value):
        return True

    if re.match(r"^[A-Za-z ]{2,}$", value):
        return True

    return False


def is_valid_passport(value: Text) -> bool:
    return bool(re.match(r"^[A-Za-z0-9]{6,15}$", value))


# ---------------------------------------------------------
# ✈️ FLIGHT SEARCH FORM VALIDATION
# ---------------------------------------------------------

class ValidateFlightSearchForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_flight_search_form"


    # ---------------- SOURCE CITY ----------------

    def validate_source_city(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict
    ) -> Dict[str, Any]:

        if is_valid_airport_or_city(value):
            return {"source_city": value.strip().title()}

        dispatcher.utter_message(
            text="❌ Please enter a valid source city or airport code (example: Delhi, Mumbai, DEL)."
        )
        return {"source_city": None}


    # ---------------- DESTINATION CITY ----------------

    def validate_destination_city(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict
    ) -> Dict[str, Any]:

        if is_valid_airport_or_city(value):
            return {"destination_city": value.strip().title()}

        dispatcher.utter_message(
            text="❌ Please enter a valid destination city or airport code (example: Singapore, London, SIN)."
        )
        return {"destination_city": None}


    # ---------------- START DATE (PAST ALLOWED) ----------------

    def validate_start_date(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict
    ) -> Dict[str, Any]:

        if not is_valid_date(value):
            dispatcher.utter_message(
                text="📅 Invalid departure date. Please use format: YYYY-MM-DD."
            )
            return {"start_date": None}

        end_val = tracker.get_slot("end_date")

        if end_val and is_valid_date(end_val):
            start = datetime.strptime(value, "%Y-%m-%d").date()
            end = datetime.strptime(end_val, "%Y-%m-%d").date()

            if start >= end:
                dispatcher.utter_message(
                    text="📅 Departure date must be before return date."
                )
                return {"start_date": None}

        return {"start_date": value}


    # ---------------- END DATE (PAST ALLOWED) ----------------

    def validate_end_date(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict
    ) -> Dict[str, Any]:

        if not is_valid_date(value):
            dispatcher.utter_message(
                text="📅 Invalid return date. Please use format: YYYY-MM-DD."
            )
            return {"end_date": None}

        start_val = tracker.get_slot("start_date")

        if start_val and is_valid_date(start_val):
            start = datetime.strptime(start_val, "%Y-%m-%d").date()
            end = datetime.strptime(value, "%Y-%m-%d").date()

            if end <= start:
                dispatcher.utter_message(
                    text="📅 Return date must be after departure date."
                )
                return {"end_date": None}

        return {"end_date": value}


    # ---------------- PASSENGER COUNT ----------------

    def validate_numeric_value(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[str, Any]:

        try:
            n = int(str(value).strip())

            if 1 <= n <= 9:
                return {"numeric_value": n}

        except Exception:
            pass

        dispatcher.utter_message(
            text="👥 Invalid passenger count. Please enter a number between 1 and 9."
        )
        return {"numeric_value": None}


    # ---------------- TRAVEL CLASS ----------------

    def validate_travel_class(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict
    ) -> Dict[str, Any]:

        allowed = ["economy", "premium", "business"]

        if value.lower() in allowed:
            return {"travel_class": value.lower()}

        dispatcher.utter_message(
            text="❌ Invalid travel class. Please choose: economy, premium, or business."
        )
        return {"travel_class": None}


class ValidateFlightCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_flight_customer_details_form"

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


    def validate_traveler_passport(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict
    ) -> Dict[Text, Any]:

        passport = str(slot_value).strip()

        pattern = r"^[A-Za-z0-9]{6,15}$"

        if not re.match(pattern, passport):
            dispatcher.utter_message(
                text="❌ Invalid passport number. Please enter a valid alphanumeric passport number (6–15 characters)."
            )
            return {"traveler_passport": None}

        return {"traveler_passport": passport.upper()}