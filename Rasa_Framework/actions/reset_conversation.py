from rasa_sdk import Action
from rasa_sdk.events import AllSlotsReset, Restarted, SessionStarted

class ActionHardReset(Action):
    def name(self):
        return "action_hard_reset"

    def run(self, dispatcher, tracker, domain):
        dispatcher.utter_message(text="Starting fresh conversation ✨")
        return [
            AllSlotsReset(),
            Restarted(),
            SessionStarted()
        ]
