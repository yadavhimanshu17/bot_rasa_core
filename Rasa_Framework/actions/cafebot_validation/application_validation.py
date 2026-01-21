from typing import Any, Dict, Text
import re

from rasa_sdk import Tracker, FormValidationAction
from rasa_sdk.executor import CollectingDispatcher


# =========================================================
# VALIDATE APPLICATION STATUS FORM
# =========================================================
class ValidateApplicationStatusForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_application_status_form"

    # -----------------------------------------------------
    # VALIDATE APPLICATION ID
    # -----------------------------------------------------
    def validate_application_id(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> Dict[Text, Any]:

        application_id = str(slot_value).strip().upper()

        pattern = r"^APP\d{3,10}$"

        if not re.match(pattern, application_id):
            dispatcher.utter_message(
                text=(
                    "❌ Invalid Application ID format.\n\n"
                    "Please enter a valid Application ID.\n"
                    "Example: APP1001"
                )
            )
            return {"application_id": None}

        return {"application_id": application_id}
