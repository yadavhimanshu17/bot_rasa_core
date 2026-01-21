from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

from typing import Any, Dict, List, Text
import requests
import uuid
import datetime
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet, FollowupAction

from actions.utils.supabase_service import fetch_sheet_rows

BACKEND_BASE_URL = "http://localhost:8000"


# =========================================================
# SET PROGRAM INQUIRY FLOW
# =========================================================
class ActionSetProgramFlow(Action):

    def name(self) -> Text:
        return "action_set_program_flow"

    def run(self, dispatcher, tracker, domain) -> List[Dict]:

        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")

        return [
            SlotSet("active_flow", "program_inquiry"),
            SlotSet("generic_id", "GEN_PROGRAM_INQUIRY"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]


# =========================================================
# SHOW PROGRAM LIST FROM SUPABASE
# =========================================================
class ActionShowPrograms(Action):

    def name(self) -> Text:
        return "action_show_programs"

    def run(self, dispatcher, tracker, domain):

        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        programs = {}

        for r in rows:
            data = r.get("data_json", {})
            prg_id = data.get("prg_id")
            name = data.get("program_name")

            if prg_id and name:
                programs[prg_id] = name

        if not programs:
            dispatcher.utter_message("No programs available at the moment.")
            return []

        buttons = [
            {
                "title": name,
                "payload": f"SELECT {pid}"
            }
            for pid, name in programs.items()
        ]

        dispatcher.utter_message(
            text="📚 Please select a program:",
            buttons=buttons
        )

        return [SlotSet("program_list", rows)]


# =========================================================
# HANDLE PROGRAM SELECTION
# =========================================================
class ActionHandleProgramAction(Action):

    def name(self):
        return "action_handle_program_action"

    def run(self, dispatcher, tracker, domain):

        user_text = tracker.latest_message.get("text", "")

        prg_id = None

        parts = user_text.upper().split()

        for part in parts:
            if part.startswith(("CS", "EN", "BU")):
                prg_id = part
                break

        if not prg_id:
            dispatcher.utter_message("Please select a valid program from the list.")
            return []

        dispatcher.utter_message(
            text="What would you like to do?",
            buttons=[
                {"title": "View Curriculum", "payload": "/program_view_curriculum"},
                {"title": "Check Requirements", "payload": "/program_check_requirements"},
                {"title": "Contact Department", "payload": "/program_contact_department"},
            ]

        )

        return [SlotSet("prg_id", prg_id)]


# =========================================================
# SHOW PROGRAM DETAILS BASED ON ACTION TYPE
# =========================================================
class ActionShowProgramDetails(Action):

    def name(self):
        return "action_show_program_details"

    def run(self, dispatcher, tracker, domain):

        prg_id = tracker.get_slot("prg_id")

        intent = tracker.latest_message.get("intent", {}).get("name")

        action_type = None

        if intent == "program_view_curriculum":
            action_type = "view_curriculum"
        elif intent == "program_check_requirements":
            action_type = "check_requirements"
        elif intent == "program_contact_department":
            action_type = "contact_department"

        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        for r in rows:
            data = r.get("data_json", {})

            if data.get("prg_id") == prg_id and data.get("action_type") == action_type:

                if action_type == "view_curriculum":
                    message = data.get("curriculum_details")

                elif action_type == "check_requirements":
                    message = data.get("admission_requirements")

                else:
                    message = data.get("department_contact")

                dispatcher.utter_message(text=message)

                dispatcher.utter_message(
                    text="Would you like us to contact you regarding this program?",
                    buttons=[
                        {"title": "Yes", "payload": "/program_affirm"},
                        {"title": "No", "payload": "/program_deny"}
                    ]
                )

                return [
                    SlotSet("action_type", action_type),
                    SlotSet("selected_program_name", data.get("program_name")),
                    SlotSet("program_category", data.get("program_category"))
                ]


        dispatcher.utter_message("Sorry, information not found.")
        return []


# =========================================================
# FINALIZE PROGRAM INQUIRY (REPORT ENDPOINT)
# =========================================================
class ActionFinalizeProgramInquiry(Action):

    def name(self) -> Text:
        return "action_finalize_program_inquiry"

    def run(self, dispatcher, tracker, domain):

        inquiry_id = str(uuid.uuid4())

        payload = {
            "inquiry_id": inquiry_id,

            # Program Info
            "prg_id": tracker.get_slot("prg_id"),
            "program_name": tracker.get_slot("selected_program_name"),
            "program_category": tracker.get_slot("program_category"),
            "action_type": tracker.get_slot("action_type"),

            # Student Details
            "student_name": tracker.get_slot("student_name"),
            "student_email": tracker.get_slot("student_email"),
            "student_phone": tracker.get_slot("student_phone"),

            # System Info
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "status": "new",

            "meta": {
                "channel": tracker.get_slot("channel"),
                "flow": "program_inquiry",
                "client_id": tracker.get_slot("client_id"),
                "generic_id": tracker.get_slot("generic_id"),
                "conversation_id": tracker.sender_id
            }
        }

        final_payload = {
            "fields": payload
        }

        try:
            resp = requests.post(
                f"{BACKEND_BASE_URL}/reports",
                json={
                    "client_id": tracker.get_slot("client_id"),
                    "generic_id": tracker.get_slot("generic_id"),
                    "report_data": final_payload
                },
                timeout=15
            )

            resp.raise_for_status()

        except Exception as e:
            dispatcher.utter_message("⚠️ Unable to save your inquiry at the moment.")
            return []

        dispatcher.utter_message(
            text=f"✅ Thank you {tracker.get_slot('student_name')}!\n\n"
                "Your inquiry has been successfully recorded.\n\n"
                f"📌 Program: {tracker.get_slot('selected_program_name')}\n"
                f"📂 Category: {tracker.get_slot('program_category')}\n"
                f"📝 Request Type: {tracker.get_slot('action_type').replace('_', ' ').title()}\n\n"
                "Our admissions team will contact you soon on:\n"
                f"📧 {tracker.get_slot('student_email')}\n"
                f"📞 {tracker.get_slot('student_phone')}\n\n"
                "Have a great day! 😊"
        )



# =========================================================
# CANCEL PROGRAM INQUIRY FLOW
# =========================================================
class ActionCancelProgramInquiry(Action):

    def name(self) -> Text:
        return "action_cancel_program_inquiry"

    def run(self, dispatcher, tracker, domain):

        dispatcher.utter_message("❌ Program inquiry process cancelled.")

        return [
            SlotSet("active_flow", None),
            SlotSet("generic_id", None),
            SlotSet("prg_id", None),
            SlotSet("action_type", None),
            SlotSet("program_list", None),
            SlotSet("student_name", None),
            SlotSet("student_email", None),
            SlotSet("student_phone", None),
        ]
