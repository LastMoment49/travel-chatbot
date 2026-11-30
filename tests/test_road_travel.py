import unittest
from contextlib import ExitStack
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx
from langchain_core.messages import HumanMessage

from app.orchestrator.graph import graph


class RoadTravelTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.route = stack.enter_context(patch("app.services.road_travel.driving_route", return_value={
            "line": [[12.97, 77.59], [12.30, 76.64]], "km": 143.5, "minutes": 160,
        }))
        stack.enter_context(patch("app.orchestrator.nlu_parser.model", None))

    def turn(self, text, state=None):
        state = dict(state or {})
        state["messages"] = [*state.get("messages", []), HumanMessage(content=text)]
        return graph.invoke(state)

    def test_bus_search_with_date_budget_and_travelers(self):
        state = self.turn("Bus from Bangalore to Mysore tomorrow for 2 people under INR 600")
        card, = state["suggestions"]
        tomorrow = date.today() + timedelta(days=1)
        self.assertEqual((card["map"]["origin"]["name"], card["destination"]), ("Bengaluru", "Mysuru"))
        self.assertEqual(card["map"]["route"]["km"], 143.5)
        link = urlsplit(card["website"]["url"])
        self.assertEqual(link.path, "/bus-tickets/bangalore-to-mysore")
        self.assertEqual(parse_qs(link.query)["onward"], [tomorrow.strftime("%d-%b-%Y")])
        self.assertEqual(state["road_context"]["budget"], 600)
        self.assertEqual(state["road_context"]["travelers"], 2)
        state = self.turn("Actually 3 people", state)
        self.assertEqual(state["road_context"]["travelers"], 3)
        self.assertEqual(state["road_context"]["destination"], "Mysuru")

    def test_road_trip_mode_switch_and_new_place_map(self):
        state = self.turn("Plan a road trip")
        self.assertEqual(state["road_context"]["awaiting"], "origin")
        state = self.turn("Bangalore", state)
        self.assertEqual(state["road_context"]["awaiting"], "destination")
        state = self.turn("Hampi", state)
        state = self.turn("Cab options", state)
        card, = state["suggestions"]
        params = parse_qs(urlsplit(card["website"]["url"]).query)
        self.assertEqual(params["pickup[formatted_address]"], ["Bengaluru, India"])
        self.assertEqual(params["dropoff[formatted_address]"], ["Hampi, India"])
        state = self.turn("Show me a map of Paris", state)
        card, = state["suggestions"]
        self.assertEqual(card["map"]["mode"], "map")
        self.assertIsNone(card["map"]["origin"])
        self.assertEqual(card["destination"], "Paris")
        self.assertTrue(card["map"]["destination"]["point"])

    def test_one_ended_requests_ask_for_origin(self):
        for query in ("I want to go to Mysore by road", "Find bus tickets to Mysore", "Road transport to Mysore"):
            with self.subTest(query=query):
                state = self.turn(query)
                self.assertEqual(state["road_context"]["awaiting"], "origin")
                self.assertEqual(state["road_context"]["destination"], "Mysuru")
                state = self.turn("Hyderabad", state)
                self.assertEqual(state["suggestions"][0]["map"]["origin"]["name"], "Hyderabad")

    def test_colloquial_car_request_reuses_the_route_after_itinerary(self):
        state = self.turn("Road trip from bantwal to kumta")
        state = self.turn("Plan a trip", state)
        self.assertFalse(state["road_active"])
        state = self.turn("i am going through car", state)
        card, = state["suggestions"]
        self.assertEqual(card["map"]["mode"], "drive")
        self.assertEqual(card["map"]["origin"]["name"], "Bantwal")
        self.assertEqual(card["destination"], "Kumta")
        self.assertTrue(card["map"]["route"])
        self.assertIsNone(card["website"])
        self.assertEqual(state["current_step"], "itinerary_awaiting_days")

    def test_car_mode_asks_only_for_missing_places(self):
        state = self.turn("i am going through car")
        self.assertIn("going by car", state["final_response"])
        self.assertEqual(state["road_context"]["awaiting"], "origin")
        state = self.turn("car", state)
        self.assertEqual(state["road_context"]["awaiting"], "origin")
        state = self.turn("Bangalore", state)
        self.assertEqual(state["road_context"]["awaiting"], "destination")
        state = self.turn("Mysore", state)
        self.assertEqual(state["suggestions"][0]["map"]["mode"], "drive")
        self.assertIn("Bengaluru to Mysuru", state["final_response"])

    def test_car_phrase_does_not_become_part_of_the_destination(self):
        state = self.turn("I am going from Bangalore to Mysore in my own car")
        self.assertIn("Driving directions from Bengaluru to Mysuru", state["final_response"])
        state = self.turn("I want to go to Hampi through car", {
            "current_step": "plan_itinerary", "hotel_params": {"city": "Hampi"},
            "road_context": {"origin": "Bantwal", "destination": "Kumta"},
        })
        self.assertEqual(state["road_context"]["awaiting"], "origin")
        self.assertEqual(state["road_context"]["destination"], "Hampi")

    def test_distance_followup_answers_with_the_saved_route(self):
        self.route.return_value["km"] = 220.5
        state = self.turn("Drive from Bantwal to Kumta")
        # A side question can leave the road view before a distance follow-up.
        state["road_active"] = False
        state = self.turn("tell me the distaance in the km", state)
        self.assertEqual(state["final_response"], "Bantwal to Kumta is about **220.5 km** by road.")
        self.assertEqual(state["suggestions"][0]["map"]["route"]["km"], 220.5)

    def test_distance_request_uses_places_named_in_the_question(self):
        for question in ("Distance from Bangalore to Mysore in km", "How far is Mysore from Bangalore?"):
            with self.subTest(question=question):
                state = self.turn(question)
                self.assertEqual(state["final_response"], "Bengaluru to Mysuru is about **143.5 km** by road.")

    def test_distance_request_remembers_intent_while_asking_for_places(self):
        state = self.turn("How many kilometres?")
        self.assertEqual(state["road_context"]["awaiting"], "origin")
        state = self.turn("Bangalore", state)
        self.assertEqual(state["road_context"]["awaiting"], "destination")
        state = self.turn("Mysore", state)
        self.assertEqual(state["final_response"], "Bengaluru to Mysuru is about **143.5 km** by road.")

    def test_distance_outage_retains_directions_without_an_estimate(self):
        self.route.side_effect = httpx.ConnectError("unavailable")
        state = self.turn("Distance from Bangalore to Mysore")
        self.assertIn("couldn’t get the road distance", state["final_response"])
        self.assertIsNone(state["suggestions"][0]["map"].get("route"))
        self.assertEqual(state["suggestions"][0]["map"]["origin"]["name"], "Bengaluru")

    def test_recommendation_map_by_position(self):
        state = {"advice_active": True, "advice_context": {"shortlist": ["Mangaluru", "Gokarna"]}}
        state = self.turn("Show me a map of the second one", state)
        self.assertEqual(state["suggestions"][0]["destination"], "Gokarna")
        self.route.assert_not_called()

    def test_routing_outage_preserves_map_and_coach_search(self):
        self.route.side_effect = httpx.ConnectError("unavailable")
        state = self.turn("Coach from Paris to Berlin")
        card, = state["suggestions"]
        self.assertEqual(card["map"]["origin"]["country"], "France")
        self.assertTrue(card["map"]["destination"]["point"])
        self.assertNotIn("route", card["map"])
        self.assertEqual(urlsplit(card["website"]["url"]).hostname, "www.rome2rio.com")

    def test_map_side_question_preserves_hotel_booking(self):
        state = {"current_step": "hotel_awaiting_guests", "hotel_params": {"city": "Kyoto"}}
        state = self.turn("Show me the map", state)
        self.assertEqual(state["suggestions"][0]["destination"], "Kyoto")
        self.assertEqual(state["current_step"], "hotel_awaiting_guests")
        state = self.turn("Hotel websites for Kyoto", state)
        self.assertFalse(state["road_active"])
        self.assertEqual(state["suggestions"][0]["website"]["name"], "Booking.com")
