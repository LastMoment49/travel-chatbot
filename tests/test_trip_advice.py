import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from langchain_core.messages import AIMessage, HumanMessage
from app.orchestrator.graph import graph


class TripAdviceTests(unittest.TestCase):
    def turn(self, text, state=None):
        state = dict(state or {})
        state["messages"] = [*state.get("messages", []), HumanMessage(content=text)]
        with patch("app.services.conversation.model", NoneModel()), patch("app.orchestrator.nlu_parser.model", None):
            state = graph.invoke(state)
        state["messages"].append(AIMessage(content=state["final_response"]))
        return state

    def test_coast_shortlist_to_filtered_hotel_search(self):
        state = self.turn("Suggest beach places in Karnataka")
        self.assertEqual([p["destination"] for p in state["suggestions"]], ["Mangaluru", "Gokarna"])
        state = self.turn("Recommend a hotel website for the second one, 2 adults, 2099-04-04 to 2099-04-07 under INR 4500 per night", state)
        card, = state["suggestions"]
        self.assertEqual(card["destination"], "Gokarna")
        url = urlsplit(card["website"]["url"])
        self.assertEqual(url.hostname, "www.booking.com")
        self.assertEqual(parse_qs(url.query), {"ss": ["Gokarna, India"], "checkin": ["2099-04-04"],
                         "checkout": ["2099-04-07"], "group_adults": ["2"], "selected_currency": ["INR"],
                         "nflt": ["price=INR-min-4500-1"]})

    def test_origin_answer_keeps_destination(self):
        state = self.turn("Find a flight website to Goa")
        state = self.turn("Mysuru", state)
        card, = state["suggestions"]
        self.assertIn("Flights from Mysuru to Goa", parse_qs(urlsplit(card["website"]["url"]).query)["q"][0])

    def test_booking_question_and_total_budget_preserve_active_stay(self):
        state = {"current_step": "hotel_awaiting_guests", "hotel_params": {"city": "Kyoto", "check_in_date": "2099-04-04"}}
        state = self.turn("Which booking website has whole apartments for a total budget of USD 600?", state)
        self.assertEqual(state["current_step"], "hotel_awaiting_guests")
        link = state["suggestions"][0]["website"]
        self.assertEqual(link["name"], "Airbnb")
        self.assertNotIn("price_max", link["url"])

    def test_no_photo_substitution_for_unlisted_city(self):
        state = self.turn("Hotel websites")
        state = self.turn("Oslo", state)
        self.assertEqual(state["suggestions"][0]["destination"], "Oslo")

    def test_typed_trip_through_last_followup(self):
        state = self.turn("plan a trip")
        self.assertEqual(state["current_step"], "itinerary_awaiting_city")
        state = self.turn("i wnat to go to manglore", state)
        self.assertEqual(state["hotel_params"]["city"], "Mangaluru")
        state = self.turn("tomorrow", state)
        self.assertIn("How many days", state["final_response"])
        state = self.turn("three days", state)
        self.assertIn("3 days", state["final_response"])
        state = self.turn("make it four days instead", state)
        self.assertIn("4 days", state["final_response"])
        state = self.turn("What should I see there?", state)
        self.assertIn("Panambur Beach", state["final_response"])
        self.assertNotIn("Custom Itinerary", state["final_response"])
        state = self.turn("book", state)
        self.assertEqual(state["advice_context"]["awaiting"], "service")
        state = self.turn("a hotel please", state)
        self.assertIn("Mangaluru", state["suggestions"][0]["website"]["url"])

    def test_free_text_can_leave_or_change_a_recommendation(self):
        state = self.turn("Suggest places")
        state = self.turn("Coorg", state)
        question = self.turn("What should I see there?", state)
        self.assertIn("Abbey Falls", question["final_response"])
        for text in ("plan atrip", "create a plain"):
            with self.subTest(text=text):
                plan = self.turn(text, question)
                self.assertEqual(plan["current_step"], "itinerary_awaiting_days")
                self.assertEqual(plan["hotel_params"]["city"], "Coorg")
        stopped = self.turn("exit", question)
        self.assertFalse(stopped["advice_active"])
        self.assertEqual(stopped["suggestions"], [])
        next_trip = self.turn("manglore", stopped)
        self.assertEqual(next_trip["hotel_params"]["city"], "Mangaluru")


class NoneModel:
    mode = "booking rules"
