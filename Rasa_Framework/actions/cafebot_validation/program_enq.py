from typing import Any, Dict, Text
import re

from rasa_sdk import Tracker, FormValidationAction
from rasa_sdk.executor import CollectingDispatcher


class ValidateStudentDetailsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_student_details_form"

    # ======================================================
    # 🧑 STUDENT NAME VALIDATION
    # ======================================================
    def validate_student_name(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> Dict[Text, Any]:

        name = str(slot_value).strip()

        # Only alphabets and spaces, min 2 chars
        if len(name) < 2 or not name.replace(" ", "").isalpha():
            dispatcher.utter_message(
                text="❌ Please enter a valid name (only letters, minimum 2 characters)."
            )
            return {"student_name": None}

        return {"student_name": name}


    # ======================================================
    # 📧 STUDENT EMAIL VALIDATION
    # ======================================================
    def validate_student_email(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> Dict[Text, Any]:

        email = str(slot_value).strip().lower()

        email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"

        if not re.match(email_pattern, email):
            dispatcher.utter_message(
                text="❌ Please enter a valid email address."
            )
            return {"student_email": None}

        return {"student_email": email}


    # ======================================================
    # 📞 STUDENT PHONE VALIDATION
    # ======================================================
    def validate_student_phone(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> Dict[Text, Any]:

        phone = re.sub(r"\D", "", str(slot_value))

        # Indian mobile number (10 digits)
        if len(phone) != 10:
            dispatcher.utter_message(
                text="❌ Please enter a valid 10-digit mobile number."
            )
            return {"student_phone": None}

        return {"student_phone": phone}
