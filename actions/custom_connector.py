# actions/live_agent_connector.py
from typing import Text, Dict, Any
from rasa.core.channels.channel import InputChannel, UserMessage, OutputChannel
from sanic import Blueprint, response
import httpx, os, asyncio

CENTRAL_BASE = os.getenv("CENTRAL_GATEWAY_URL", "http://localhost:8000")


class LiveAgentOutputChannel(OutputChannel):
    @classmethod
    def name(cls) -> Text:
        return "live_agent_output"

    async def send_text_message(self, recipient_id: Text, message: Text, **kwargs: Any) -> None:
        print(f"[RASA BOT -> {recipient_id}]: {message}")
        return


class LiveAgentRESTInput(InputChannel):
    def name(self) -> Text:
        return "live_agent_rest"

    def blueprint(self, on_new_message):
        custom_webhook = Blueprint("live_agent_rest_webhook", __name__)

        @custom_webhook.route("/webhook", methods=["POST"])
        async def receive(request):
            data = request.json or {}
            text = data.get("message")
            sender_id = data.get("sender", "default")
            metadata = data.get("metadata", {})

            print(f"[LiveAgentREST] Incoming from {sender_id}: {text} | metadata={metadata}")

            client_id = metadata.get("client_id", "CFSD001")

            session_id = None
            try:
                async with httpx.AsyncClient() as client:
                    r = await client.get(
                    f"{CENTRAL_BASE}/live_agent_sessions/by_user/{client_id}/{sender_id}",
                        timeout=5,
                    )
                    if r.status_code == 200:
                        session_id = r.json().get("session_id")
            except Exception as e:
                print(f"[LiveAgentREST] Session lookup error: {e}")

            if session_id:
                try:
                    async with httpx.AsyncClient() as client:
                        forward_resp = await client.post(
                            f"{CENTRAL_BASE}/live_agent_sessions/forward",
                            json={"session_id": session_id, "message": text, "metadata": metadata},
                            timeout=5,
                        )
                        if forward_resp.status_code == 200:
                            print(f"[FORWARDED] {sender_id} -> Agent ({session_id}): {text}")
                            return response.json({"status": "forwarded_to_agent", "session_id": session_id})
                        else:
                            print(f"[LiveAgentREST] Forward failed: {forward_resp.text}")
                except Exception as e:
                    print(f"[LiveAgentREST] Forward error: {e}")

            print(f"[LiveAgentREST] Sending to Rasa bot: {sender_id} -> {text}")
            user_msg = UserMessage(
                text=text,
                output_channel=LiveAgentOutputChannel(),
                sender_id=sender_id,
                input_channel=self.name(),
                metadata=metadata,
            )
            await on_new_message(user_msg)
            return response.json({"status": "message_received", "forwarded_to_agent": bool(session_id)})

        return custom_webhook
