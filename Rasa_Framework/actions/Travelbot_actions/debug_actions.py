from rasa_sdk import Action

class ActionDebugContext(Action):
    def name(self):
        return "action_debug_context"

    async def run(self, dispatcher, tracker, domain):
        print("\n===== DEBUG CONTEXT =====")
        print("SENDER:", tracker.sender_id)
        print("METADATA:", tracker.latest_message.get("metadata"))
        dispatcher.utter_message("Context OK")
        return []
