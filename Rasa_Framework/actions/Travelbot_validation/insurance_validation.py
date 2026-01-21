from typing import Any, Text, Dict
from rasa_sdk import Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.forms import FormValidationAction


class ValidateInsuranceForm(FormValidationAction):

    def name(self) -> Text:
        return "validate_insurance_form"

    # ---------------- AGE VALIDATION ----------------
    def validate_numeric_value(
        self,
        value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> Dict[Text, Any]:

        if value is None:
            dispatcher.utter_message(
                text="⚠️ Please enter your age in numbers."
            )
            return {"numeric_value": None}

        try:
            age = int(str(value).strip())

            if age < 1 or age > 100:
                dispatcher.utter_message(
                    text="⚠️ Age must be between 1 and 100. Please enter a valid age."
                )
                return {"numeric_value": None}

        except Exception:
            dispatcher.utter_message(
                text="⚠️ Invalid input. Please enter age as a number (e.g. 25)."
            )
            return {"numeric_value": None}

        return {"numeric_value": age}
