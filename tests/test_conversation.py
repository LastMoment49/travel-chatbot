import json
import unittest
from contextlib import ExitStack
from functools import partial
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from langchain_core.messages import HumanMessage

from app.config import settings
from app.main import app
from app.orchestrator.conversation_flow import run_conversation_turn


class ChatWebhookTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.client = stack.enter_context(TestClient(app))
        self.sent = []
        self.status, self.body = 200, {"reply": "Where would you like to go?"}

        def webhook(request):
            self.assertEqual(str(request.url), settings.N8N_WEBHOOK_URL)
            self.assertEqual(request.method, "POST")
            self.sent.append(json.loads(request.content))
            return httpx.Response(self.status, json=self.body)

        client_factory = partial(httpx.AsyncClient, transport=httpx.MockTransport(webhook))
        stack.enter_context(patch.object(settings, "N8N_WEBHOOK_URL", "https://n8n.example.test/webhook/chat"))
        stack.enter_context(patch("app.api.routes.httpx.AsyncClient", client_factory))
        stack.enter_context(patch("app.api.routes.sessions", {}))
        stack.enter_context(patch("app.api.routes.save_session"))
        stack.enter_context(patch("app.api.routes.audit_service.log_event"))

    def send(self, message, request_id):
        return self.client.post("/api/chat", json={
            "session_id": "session-1",
            "request_id": request_id,
            "message": message,
        })

    def test_chat_uses_webhook_reply_and_reuses_it_for_a_duplicate_request(self):
        response = self.send("Hello", "turn-1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], self.body["reply"])
        self.assertEqual(self.send("Hello", "turn-1").json(), response.json())

        self.body = {"reply": "Mysuru is known for its palace."}
        self.assertEqual(self.send("Mysuru", "turn-2").json()["message"], self.body["reply"])
        self.assertEqual(self.sent, [
            {"message": "Hello", "chatInput": "Hello", "sessionId": "session-1", "requestId": "turn-1"},
            {"message": "Mysuru", "chatInput": "Mysuru", "sessionId": "session-1", "requestId": "turn-2"},
        ])

    def test_chat_can_retry_after_a_workflow_failure_or_missing_reply(self):
        self.status, self.body = 503, {"error": "Temporary failure"}
        self.assertEqual(self.send("Hello", "turn-1").status_code, 502)
        self.status, self.body = 200, {"message": "Workflow was started"}
        self.assertEqual(self.send("Hello", "turn-1").status_code, 502)
        self.status, self.body = 200, {"reply": "Hello!"}
        response = self.send("Hello", "turn-1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message"], "Hello!")
        self.assertEqual(len(self.sent), 3)


class BookingRulesTests(unittest.TestCase):
    def test_payment_claim_does_not_issue_ticket(self):
        state = {
            "current_step": "hotel_summary",
            "selected_hotel": {"name": "Demo stay"},
            "messages": [HumanMessage(content="Payment done")],
        }
        result = run_conversation_turn(state)
        self.assertEqual(result["current_step"], "hotel_summary")
        self.assertIsNone(result.get("ticket"))

    def test_flight_request_handles_misspelled_cities(self):
        result = run_conversation_turn({
            "messages": [HumanMessage(content="Book a flight from manglore to banglore")],
        })
        self.assertEqual(result["current_step"], "awaiting_departure_date")
        self.assertEqual(result["flight_params"]["origin"], "IXE")
