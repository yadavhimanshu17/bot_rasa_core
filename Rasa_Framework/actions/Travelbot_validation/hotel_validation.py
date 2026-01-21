# actions/hotel_validation.py

from typing import Any, Text, Dict, Optional
from rasa_sdk import Tracker
from rasa_sdk.types import DomainDict
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction
import datetime
import re


# --------------------------------------------------
# 🛠 DATE PARSING HELPER
# --------------------------------------------------
def parse_date(value: Text) -> Optional[datetime.date]:
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    except Exception:
        return None


# --------------------------------------------------
# 🏨 HOTEL SEARCH FORM VALIDATION
# --------------------------------------------------
class ValidateHotelSearchForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_hotel_search_form"


    # =========================================================
    # 📍 DESTINATION CITY VALIDATION
    # =========================================================
    def validate_destination_city(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        city = str(value).strip()

        if not city or len(city) < 2:
            dispatcher.utter_message(
                text="📍 Please enter a valid city name for hotel search."
            )
            return {"destination_city": None}

        # Only letters and spaces allowed
        if not re.match(r"^[a-zA-Z ]+$", city):
            dispatcher.utter_message(
                text="📍 City name should contain only letters (example: Delhi, Mumbai, Singapore)."
            )
            return {"destination_city": None}

        return {"destination_city": city.title()}


    # =========================================================
    # 📅 CHECK-IN DATE VALIDATION
    # =========================================================
    def validate_start_date(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        check_in = parse_date(value)

        if not check_in:
            dispatcher.utter_message(
                text="📅 Please enter a valid check-in date in format YYYY-MM-DD."
            )
            return {"start_date": None}

        today = datetime.date.today()

        if check_in < today:
            dispatcher.utter_message(
                text="📅 Check-in date cannot be in the past. Please enter a future date."
            )
            return {"start_date": None}

        check_out_raw = tracker.get_slot("end_date")

        if check_out_raw:
            check_out = parse_date(check_out_raw)

            if check_out and check_in >= check_out:
                dispatcher.utter_message(
                    text="📅 Check-in date must be before the check-out date."
                )
                return {"start_date": None}

        return {"start_date": value}


    # =========================================================
    # 📅 CHECK-OUT DATE VALIDATION
    # =========================================================
    def validate_end_date(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        check_out = parse_date(value)

        if not check_out:
            dispatcher.utter_message(
                text="📅 Please enter a valid check-out date in format YYYY-MM-DD."
            )
            return {"end_date": None}

        check_in_raw = tracker.get_slot("start_date")

        if check_in_raw:
            check_in = parse_date(check_in_raw)

            if check_in and check_out <= check_in:
                dispatcher.utter_message(
                    text="📅 Check-out date must be after the check-in date."
                )
                return {"end_date": None}

        max_stay = 30

        if check_in_raw:
            check_in = parse_date(check_in_raw)

            if check_in and (check_out - check_in).days > max_stay:
                dispatcher.utter_message(
                    text="📅 Maximum stay allowed is 30 days. Please adjust your dates."
                )
                return {"end_date": None}

        return {"end_date": value}


    # =========================================================
    # 👥 GUEST COUNT VALIDATION
    # =========================================================
    def validate_numeric_value(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict,
    ) -> Dict[Text, Any]:

        try:
            guests = int(str(value).strip())

        except Exception:
            dispatcher.utter_message(
                text="👥 Please enter a valid number of guests (example: 1, 2, 3)."
            )
            return {"numeric_value": None}

        if guests < 1:
            dispatcher.utter_message(
                text="👥 Number of guests must be at least 1."
            )
            return {"numeric_value": None}

        if guests > 4:
            dispatcher.utter_message(
                text="👥 Maximum 4 guests allowed per booking."
            )
            return {"numeric_value": None}

        return {"numeric_value": guests}


# Customer Details Validation
class ValidateHotelCustomerDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_hotel_customer_details_form"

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