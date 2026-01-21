# actions/shared_actions.py
import os
import logging
from typing import Any, Dict, List, Text

import httpx
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import (
    SlotSet,
    ConversationPaused,
    ConversationResumed,
    SessionStarted,
    ActionExecuted,
)

logger = logging.getLogger(__name__)
CENTRAL_BASE = os.getenv("CENTRAL_GATEWAY_URL", "http://localhost:8000")


class ActionSessionStart(Action):

    def name(self) -> Text:
        return "action_session_start"

    async def run(
        self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]
    ) -> List:

        events = [SessionStarted()]

        sender_id = tracker.sender_id or ""

        # ONLY underscore based parsing
        parts = sender_id.split("_", 2)

        if len(parts) >= 2:
            client_id = parts[0]
            channel = parts[1]

            events.append(SlotSet("client_id", client_id))

            # EXACTLY as per your requirement
            events.append(SlotSet("channel", channel))

            logger.debug(
                f"Parsed sender_id successfully -> client_id: {client_id}, channel: {channel}"
            )

        else:
            logger.debug(
                "sender_id not parsable in session start: %s", sender_id
            )

        events.append(ActionExecuted("action_listen"))

        return events
