from dotenv import load_dotenv
load_dotenv()

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.append(str(BASE_DIR))

from typing import Any, Dict, List, Text
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

from actions.utils.supabase_service import fetch_sheet_rows


# =========================================================
# SET APPLICATION STATUS FLOW
# =========================================================
class ActionSetApplicationStatusFlow(Action):

    def name(self) -> Text:
        return "action_set_application_status_flow"

    def run(self, dispatcher, tracker, domain) -> List[Dict]:

        metadata = tracker.latest_message.get("metadata", {})

        channel = metadata.get("client_channel")
        client_id = metadata.get("client_id")

        return [
            SlotSet("active_flow", "application_status"),
            SlotSet("generic_id", "GEN_APPLICATION_STATUS"),
            SlotSet("client_id", client_id),
            SlotSet("channel", channel),
        ]


# =========================================================
# FETCH & SHOW APPLICATION STATUS
# =========================================================
class ActionFetchApplicationStatus(Action):

    def name(self) -> Text:
        return "action_fetch_application_status"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> List[Dict[Text, Any]]:

        application_id = tracker.get_slot("application_id")
        client_id = tracker.get_slot("client_id")
        generic_id = tracker.get_slot("generic_id")

        if not application_id:
            dispatcher.utter_message("❌ Application ID not received. Please try again.")
            return []

        rows = fetch_sheet_rows(
            client_id=client_id,
            generic_id=generic_id,
            filters={}
        )

        if not rows:
            dispatcher.utter_message("⚠️ No application data available at the moment.")
            return []

        # 🔹 Find matching application
        matched = None
        for r in rows:
            data = r.get("data_json", {})
            if data.get("application_id") == application_id:
                matched = data
                break

        if not matched:
            dispatcher.utter_message(
                "❌ Sorry, we could not find any application with this ID.\n\n"
                "Please check the Application ID and try again."
            )
            return []

        # 🔹 Extract data from sheet
        name = matched.get("applicant_name", "Applicant")
        email = matched.get("email", "-")
        phone = matched.get("phone", "-")
        program = matched.get("program_applied", "-")
        status = matched.get("application_status", "-")
        submission_date = matched.get("submission_date", "-")
        last_updated = matched.get("last_updated", "-")
        review_start = matched.get("review_start_date", "-")
        review_end = matched.get("expected_review_end", "-")
        missing_docs = matched.get("missing_documents", "-")
        next_steps = matched.get("next_steps", "-")
        remarks = matched.get("remarks", "-")

        status_upper = status.upper()

        if status_upper == "COMPLETE":
            message = f"""
🎉 **Application Status: COMPLETE**

👤 Name: {name}
📌 Application ID: {application_id}
🎓 Program: {program}

📧 Email: {email}
📞 Phone: {phone}

📅 Submitted On: {submission_date}
🕒 Last Updated: {last_updated}

👉 Next Steps:
{next_steps}
"""

        elif status_upper == "IN REVIEW":
            message = f"""
⏳ **Application Status: IN REVIEW**

👤 Name: {name}
📌 Application ID: {application_id}
🎓 Program: {program}

📧 Email: {email}
📞 Phone: {phone}

📅 Submitted On: {submission_date}
🕒 Last Updated: {last_updated}
🗓 Review Start Date: {review_start}
⏰ Expected Review End: {review_end}

📝 Remarks:
{remarks}
"""

        elif status_upper == "INCOMPLETE":
            message = f"""
⚠️ **Application Status: INCOMPLETE**

👤 Name: {name}
📌 Application ID: {application_id}
🎓 Program: {program}

📧 Email: {email}
📞 Phone: {phone}

📅 Submitted On: {submission_date}
🕒 Last Updated: {last_updated}

❗ Missing Documents:
{missing_docs}

👉 Next Steps:
{next_steps}
"""

        else:
            message = f"""
ℹ️ **Application Status: {status_upper}**

👤 Name: {name}
📌 Application ID: {application_id}
🎓 Program: {program}

🕒 Last Updated: {last_updated}
"""

        dispatcher.utter_message(text=message.strip())

        return []
