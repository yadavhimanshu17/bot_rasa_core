from typing import Text, Dict, Any, List

from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher



class ActionAskSourceCity(Action):

    def name(self) -> Text:
        return "action_ask_source_city"

    def run(self, dispatcher, tracker, domain):

        # Source city sirf Flight me use hota hai
        dispatcher.utter_message(
            text="✈️ From which city will you start your journey?\n_Example: Delhi, Mumbai_"
        )
        return []

class ActionAskDestinationCity(Action):

    def name(self) -> Text:
        return "action_ask_destination_city"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        text = "Which destination city?"

        if active_flow == "flight":
            text = "🌍 Where would you like to travel?\n_Example: Dubai, London_"

        elif active_flow == "hotel":
            text = "🏨 In which city would you like to book the hotel?"

        elif active_flow == "package":
            text = "📦 Which destination are you looking for holiday packages?"

        elif active_flow == "visa":
            text = "🏙️ Which city are you travelling to?"

        dispatcher.utter_message(text=text)
        return []



class ActionAskStartDate(Action):

    def name(self) -> Text:
        return "action_ask_start_date"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        if active_flow == "flight":
            text = "📅 What is your **departure date**?\n_Format: YYYY-MM-DD_"

        elif active_flow == "hotel":
            text = "📅 What is your **check-in date**?\n_Format: YYYY-MM-DD_"
        
        elif active_flow == "catering":
            text = "📅 On which date is your event?"

        else:
            text = "📅 Please provide the start date.\n_Format: YYYY-MM-DD_"

        dispatcher.utter_message(text=text)
        return []
    
    
class ActionAskEndDate(Action):

    def name(self) -> Text:
        return "action_ask_end_date"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        if active_flow == "flight":
            text = "📅 What is your **return date**?\n_Format: YYYY-MM-DD_"

        elif active_flow == "hotel":
            text = "📅 What is your **check-out date**?\n_Format: YYYY-MM-DD_"

        else:
            text = "📅 Please provide the end date.\n_Format: YYYY-MM-DD_"

        dispatcher.utter_message(text=text)
        return []



class ActionAskNumericValue(Action):

    def name(self) -> Text:
        return "action_ask_numeric_value"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict]:

        active_flow = tracker.get_slot("active_flow")

        # Default fallback text
        text = "Please enter a number."

        # Flow-specific UX text
        if active_flow == "flight":
            text = "👥 How many passengers are travelling for this flight?"

        elif active_flow == "hotel":
            text = "👥 How many guests will be staying at the hotel?"

        elif active_flow == "package":
            text = "👥 How many travellers are going on this package?"

        elif active_flow == "insurance":
            text = "🎂 What is the traveller's age?"

        elif active_flow == "table":
            text = "👥 For how many people should I book the table?"
        
        elif active_flow == "catering":
            text = "👥 How many people will attend the event?"
            
        dispatcher.utter_message(text=text)
        return []


# customer_details_ask_actions

# =========================================================
# 🧑 ASK CUSTOMER NAME
# =========================================================
class ActionAskCustomerName(Action):

    def name(self) -> Text:
        return "action_ask_customer_name"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        if active_flow == "flight":
            text = "✈️ May I have your **full name** for the flight booking?"

        elif active_flow == "hotel":
            text = "🏨 Please share your **full name** for the hotel booking."

        elif active_flow == "package":
            text = "📦 May I know the **traveller's full name**?"

        elif active_flow == "order":
            text = "🛒 Please tell me your **full name** for the order."

        elif active_flow == "table":
            text = "🍽️ May I have your **name** for the table reservation?"
            
        elif active_flow == "catering":
            text = "🧑 Please share your **full name** for the catering booking."
            
        else:
            text = "Please tell me your full name."

        dispatcher.utter_message(text=text)
        return []


# =========================================================
# 📧 ASK CUSTOMER EMAIL
# =========================================================
class ActionAskCustomerEmail(Action):

    def name(self) -> Text:
        return "action_ask_customer_email"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        if active_flow == "flight":
            text = "📧 Which **email address** should I send your ticket to?"

        elif active_flow == "hotel":
            text = "📧 Please share your **email** for the booking confirmation."

        elif active_flow == "package":
            text = "📧 May I have your **email address** for the itinerary?"

        elif active_flow == "order":
            text = "📧 Please provide your **email** for the order receipt."

        elif active_flow == "table":
            text = "📧 Where should I send your **reservation confirmation**?"
        
        elif active_flow == "catering":
            text = "📧 Please provide your **email address** for the catering confirmation."

        else:
            text = "Please provide your email address."

        dispatcher.utter_message(text=text)
        return []


# =========================================================
# 📞 ASK CUSTOMER PHONE
# =========================================================
class ActionAskCustomerPhone(Action):

    def name(self) -> Text:
        return "action_ask_customer_phone"

    def run(self, dispatcher, tracker, domain):

        active_flow = tracker.get_slot("active_flow")

        if active_flow == "flight":
            text = "📞 Please share your **contact number** in case the airline needs to reach you."

        elif active_flow == "hotel":
            text = "📞 May I have your **phone number** for the hotel booking?"

        elif active_flow == "package":
            text = "📞 Please provide a **contact number** for this package."

        elif active_flow == "order":
            text = "📞 Kindly share your **phone number** for order updates."

        elif active_flow == "table":
            text = "📞 May I have your **contact number** for the reservation?"
        
        elif active_flow == "catering":
            text = "📞 Please share your **contact number** for this catering booking."

        else:
            text = "Please share your phone number."

        dispatcher.utter_message(text=text)
        return []