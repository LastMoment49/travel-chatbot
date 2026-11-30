import unittest
from unittest.mock import patch
from langchain_core.messages import HumanMessage

from app.orchestrator.graph import graph
from app.services.conversation import Turn


class ConversationTests(unittest.TestCase):
    def ask(self, state, text, turn):
        state = {**state, "messages": [*state.get("messages", []), HumanMessage(content=text)]}
        with patch("app.orchestrator.nlu_parser.understand", return_value=turn):
            return graph.invoke(state)

    def test_side_question_preserves_search(self):
        flight = {"origin": "IXE", "destination": "BLR"}
        state = {"current_step": "awaiting_departure_date", "flight_params": flight}
        result = self.ask(state, "What should I pack?", Turn(action="answer", text="Pack a light layer."))
        self.assertTrue(result["conversation_only"])
        self.assertEqual(result["flight_params"], flight)
        self.assertEqual(result["current_step"], state["current_step"])
        self.assertEqual(result["final_response"], "Pack a light layer.")

    def test_revised_destination_reaches_demo_offers(self):
        flight = {"origin": "SFO", "destination": "LAX", "departure_date": "2099-06-10", "journey_type": "One Way"}
        state = {"current_step": "flight_selecting", "flight_params": flight, "selected_flight": {"price": "old fare"}}
        fix = Turn(action="edit_flight", text="Fly to Seattle instead", destination="SEA")
        with patch.dict("os.environ", {"SERPAPI_API_KEY": ""}):
            result = self.ask(state, "Actually Seattle", fix)
        self.assertEqual(result["current_step"], "flight_selecting")
        self.assertEqual(result["selected_flight"], {})
        self.assertTrue(result["options_to_show"])
        for offer in result["options_to_show"]:
            self.assertEqual((offer["origin_airport"], offer["destination_airport"]), ("SFO", "SEA"))
            self.assertIn("Jun", offer["departure_date"])
        self.assertIn("sample fares", result["final_response"])

    def test_payment_claim_does_not_issue_ticket(self):
        state = {"current_step": "hotel_summary", "selected_hotel": {"name": "Demo stay"}}
        result = self.ask(state, "Payment done", None)
        self.assertEqual(result["current_step"], "hotel_summary")
        self.assertIsNone(result.get("ticket"))

    def test_question_about_displayed_fares_preserves_choices(self):
        state = {"current_step": "flight_selecting",
                 "options_to_show": [{"airline_name": "Air India", "price": "INR 28,869"}],
                 "messages": [HumanMessage(content="Which has the lowest fare?")]}
        with patch("app.services.conversation.model") as model:
            model.complete.side_effect = ['{"intent":"ask"}', "Air India is INR 28,869."]
            result = graph.invoke(state)
        self.assertEqual("flight_selecting", result["current_step"])
        self.assertEqual(state["options_to_show"], result["options_to_show"])
        self.assertIn("28,869", result["final_response"])
        self.assertIn("28,869", model.complete.call_args.args[0][0]["content"])

    def test_hotel_remembers_city_and_nights_until_arrival_is_supplied(self):
        turn = Turn(action="hotel", text="A room in Mysuru for a couple of nights", city="Mysuru", nights=2)
        state = self.ask({}, turn.text, turn)
        self.assertEqual("hotel_awaiting_check_in", state["current_step"])
        self.assertIn("Mysuru", state["final_response"])
        self.assertFalse(state["hotel_params"].get("check_in_date"))
        state = self.ask(state, "2099-06-01", None)
        self.assertEqual("2099-06-03", state["hotel_params"]["check_out_date"])
        self.assertEqual("hotel_awaiting_guests", state["current_step"])

    def test_model_unavailable_keeps_booking_working(self):
        result = self.ask({}, "Book a flight from manglore to banglore", None)
        self.assertEqual(result["current_step"], "awaiting_departure_date")
        self.assertEqual(result["flight_params"]["origin"], "IXE")
