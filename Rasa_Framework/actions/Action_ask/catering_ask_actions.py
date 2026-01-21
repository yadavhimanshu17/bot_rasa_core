from typing import Text

from rasa_sdk import Action, Tracker



class ActionAskDeliveryTime(Action):
    def name(self):
        return "action_ask_delivery_time"

    def run(self, dispatcher, tracker, domain):
        dispatcher.utter_message(
            text="Please enter delivery time in 24-hour format (HH:MM)\nExample: 19:30"
        )
        return []



