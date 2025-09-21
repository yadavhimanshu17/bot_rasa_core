# actions/validators_support.py
import re
from typing import Any, Dict, Text, List
from rasa_sdk import ValidationAction, FormValidationAction
from rasa_sdk.types import DomainDict
from rasa_sdk import Tracker
from rasa_sdk.executor import CollectingDispatcher
from datetime import datetime


CLIENT_ID_RE = re.compile(r"^[A-Za-z]{2,}\d{0,}$")  # loosened pattern; adjust as needed

def _norm(v):
    return (v or "").strip()

def _parse_date(s: Text):
    s = _norm(s)
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except Exception:
            pass
    return None

def _parse_time(s: Text):
    s = _norm(s)
    if not s:
        return None
    for fmt in ("%H:%M",):
        try:
            return datetime.strptime(s, fmt).time().isoformat(timespec="minutes")
        except Exception:
            pass
    return None


class ValidateDemoForm(FormValidationAction):
    def name(self) -> Text:
        return "validate_demo_form"

    async def required_slots(
        self,
        slots_mapped_in_domain: List[Text],
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> List[Text]:
        # keep order from domain
        return slots_mapped_in_domain

    def validate_client_id(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        val = _norm(slot_value).upper()
        if CLIENT_ID_RE.match(val):
            return {"client_id": val}
        dispatcher.utter_message(text="❌ Client ID must be like CFSD001.")
        return {"client_id": None}

    def validate_client_email(self, slot_value: Any, dispatcher, tracker, domain) -> Dict:
        val = _norm(slot_value)
        if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", val, flags=re.I):
            return {"client_email": val}
        dispatcher.utter_message(text="Please provide a valid email address.")
        return {"client_email": None}

    def validate_client_phone(self, slot_value: Any, dispatcher, tracker, domain) -> Dict:
        digits = re.sub(r"\D", "", _norm(slot_value))
        if len(digits) == 10:
            return {"client_phone": digits}
        dispatcher.utter_message(text="Phone number must be 10 digits.")
        return {"client_phone": None}

    def validate_demo_date(self, slot_value: Any, dispatcher, tracker, domain) -> Dict:
        d = _parse_date(slot_value)
        if d:
            return {"demo_date": d}
        dispatcher.utter_message(text="Date format: YYYY-MM-DD (or DD-MM-YYYY).")
        return {"demo_date": None}

    def validate_demo_time(self, slot_value: Any, dispatcher, tracker, domain) -> Dict:
        t = _parse_time(slot_value)
        if t:
            return {"demo_time": t}
        dispatcher.utter_message(text="Time format: HH:MM (24h).")
        return {"demo_time": None}

    # simple mandatory text
    def validate_service_type(self, slot_value, dispatcher, tracker, domain) -> Dict:
        v = _norm(slot_value)
        if v:
            return {"service_type": v}
        dispatcher.utter_message(text="Please mention a service.")
        return {"service_type": None}

    def validate_client_name(self, slot_value, dispatcher, tracker, domain) -> Dict:
        v = _norm(slot_value)
        if v:
            return {"client_name": v}
        dispatcher.utter_message(text="Please share your full name.")
        return {"client_name": None}

    def validate_notes(self, slot_value, dispatcher, tracker, domain) -> Dict:
        # notes optional, normalize
        return {"notes": _norm(slot_value)}






class ValidateSupportForm(FormValidationAction):
    def name(self) -> Text:
        return "validate_support_form"

    async def required_slots(self, slots_mapped_in_domain, dispatcher, tracker, domain: DomainDict):
        return slots_mapped_in_domain

    def validate_client_id(self, slot_value: Any, dispatcher: CollectingDispatcher, tracker: Tracker, domain: DomainDict) -> Dict:
        v = _norm(slot_value).upper()
        if CLIENT_ID_RE.match(v):
            return {"client_id": v}
        dispatcher.utter_message(text="❌ Client ID looks invalid. Example: CFSD001")
        return {"client_id": None}

    def validate_ticket_subject(self, slot_value, dispatcher, tracker, domain):
        v = _norm(slot_value)
        if v:
            return {"ticket_subject": v}
        dispatcher.utter_message(text="Please provide a short subject for the ticket.")
        return {"ticket_subject": None}

    def validate_ticket_description(self, slot_value, dispatcher, tracker, domain):
        v = _norm(slot_value)
        if len(v) >= 5:
            return {"ticket_description": v}
        dispatcher.utter_message(text="Please describe the issue in a bit more detail.")
        return {"ticket_description": None}

    def validate_priority(self, slot_value, dispatcher, tracker, domain):
        v = _norm(slot_value).lower()
        allowed = {"low", "medium", "high", "urgent"}
        if not v:
            return {"priority": "low"}
        if v in allowed:
            return {"priority": v}
        dispatcher.utter_message(text="Priority must be one of: low, medium, high, urgent.")
        return {"priority": None}

    def validate_client_email(self, slot_value, dispatcher, tracker, domain):
        v = _norm(slot_value)
        if "@" in v and "." in v:
            return {"client_email": v}
        dispatcher.utter_message(text="Please enter a valid email.")
        return {"client_email": None}

    def validate_client_phone(self, slot_value, dispatcher, tracker, domain):
        digits = re.sub(r"\D", "", _norm(slot_value))
        if len(digits) >= 10:
            return {"client_phone": digits}
        dispatcher.utter_message(text="Phone number must be at least 10 digits.")
        return {"client_phone": None}





class ValidatePricingForm(FormValidationAction):
    def name(self) -> Text:
        return "validate_pricing_form"

    async def required_slots(
        self,
        slots_mapped_in_domain: List[Text],
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> List[Text]:
        # keep order from domain
        return slots_mapped_in_domain

    def validate_client_id(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        val = _norm(slot_value).upper()
        if CLIENT_ID_RE.match(val):
            return {"client_id": val}
        dispatcher.utter_message(text="❌ Client ID must be like CFSD001.")
        return {"client_id": None}