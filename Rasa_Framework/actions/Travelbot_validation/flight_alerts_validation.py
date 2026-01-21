from typing import Any, Dict, Text

from rasa_sdk import Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction

import re


class ValidateTravelAlertsForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_travel_alerts_form"

    # -----------------------------
    # VALIDATION FOR PNR ONLY
    # -----------------------------
    def validate_identifier(
        self,
        value: Text,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> Dict[Text, Any]:

        if not value:
            dispatcher.utter_message(
                text="Please enter your 6-character PNR number."
            )
            return {"identifier": None}

        value = value.strip().upper()

        # -------- PNR CHECK (ALPHANUMERIC 6) --------
        pnr_regex = r"^[A-Z0-9]{6}$"

        if re.match(pnr_regex, value):
            return {"identifier": value}

        # -------- INVALID INPUT --------
        dispatcher.utter_message(
            text="⚠️ Invalid PNR. Please enter a valid 6-character alphanumeric PNR (example: AB12CD)."
        )

        return {"identifier": None}
