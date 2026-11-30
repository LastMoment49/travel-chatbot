"""Understand a chat turn before handing a booking request to the existing workflows."""
import json
import logging
import re
import secrets
import socket
import subprocess
import time
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import httpx
from langchain_core.messages import AIMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from app.config import settings
from app.services.destinations import DESTINATIONS, catalog_destination
from app.services.trip_advice import BOOKING, COUNT_WORDS, PLAN_REQUEST, SITE, advice_request, known_locations

logger = logging.getLogger(__name__)
ASSETS = Path(__file__).resolve().parents[3] / ".cache" / "sanchari-ai"
MODEL = ASSETS / "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
SERVER = ASSETS / "runtime" / "llama-server.exe"


class Turn(BaseModel):
    action: Literal["answer", "flight", "hotel", "itinerary", "continue", "edit_flight", "recommend"]
    text: str = Field(min_length=1)
    origin: str | None = Field(default=None, max_length=100)
    destination: str | None = Field(default=None, max_length=100)
    city: str | None = None
    nights: int | None = Field(default=None, ge=1, le=365)
    departure_date: date | None = None
    return_date: date | None = None
    check_in_date: date | None = None
    check_out_date: date | None = None
    option_number: int | None = Field(default=None, ge=1)
    fare_class: str | None = None
    journey_type: Literal["One Way", "Round Trip"] | None = None


class OfferIntent(BaseModel):
    intent: Literal["ask", "act"]


class StayDates(BaseModel):
    quote: str = Field(min_length=1, description="Exact traveler wording that specifies a calendar date")
    value: date


class StayRequest(BaseModel):
    city: str | None
    nights: int | None = Field(ge=1, le=365)
    check_in: StayDates | None
    check_out: StayDates | None


class ConversationModel:
    def __init__(self):
        self.cloud = ChatGroq(model=settings.LLM_MODEL, api_key=settings.GROQ_API_KEY,
                              temperature=0.1, timeout=35, max_retries=0) if settings.GROQ_API_KEY else None
        self.endpoint = None
        self.local_token = secrets.token_urlsafe(24)

    def __bool__(self):
        return self.mode != "booking rules"

    @property
    def mode(self):
        return "cloud" if self.cloud else "local" if self.endpoint else "booking rules"

    def complete(self, messages, schema=None, max_tokens=420):
        if self.cloud:
            client = self.cloud.bind(max_tokens=max_tokens)
            if schema:
                client = client.bind(response_format={"type": "json_object"})
                system = messages[0]["content"] + "\nUse this JSON schema: " + json.dumps(schema)
                messages = [{"role": "system", "content": system}, *messages[1:]]
            return client.invoke([(m["role"], m["content"]) for m in messages]).content
        if not self.endpoint:
            raise RuntimeError("No language model is running")
        body = {"model": "sanchari", "messages": messages, "temperature": 0 if schema else 0.15,
                "max_tokens": max_tokens, "stream": False}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "turn", "schema": schema}}
        response = httpx.post(self.endpoint + "/v1/chat/completions", json=body, headers={"Authorization": f"Bearer {self.local_token}"},
                              timeout=65, trust_env=False)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    def invoke(self, messages, max_tokens=1100):
        roles = {"system": "system", "ai": "assistant", "human": "user"}
        return AIMessage(content=self.complete([{"role": roles[m.type], "content": m.content} for m in messages], max_tokens=max_tokens))


model = ConversationModel()


@contextmanager
def run_local_model():
    if model.cloud or not (SERVER.is_file() and MODEL.is_file()):
        yield
        return
    with socket.socket() as port_socket:
        port_socket.bind(("127.0.0.1", 0))
        port = port_socket.getsockname()[1]
    endpoint = f"http://127.0.0.1:{port}"
    args = [str(SERVER), "-m", str(MODEL), "--alias", "sanchari", "--host", "127.0.0.1",
            "--port", str(port), "-c", "6144", "-np", "1", "-ngl", "99", "-b", "256",
            "-ub", "128", "--no-ui", "--api-key", model.local_token]
    if settings.LOCAL_AI_DEVICE:
        args.extend(["--device", settings.LOCAL_AI_DEVICE])
    process = None
    try:
        with (ASSETS / "model.log").open("ab") as output:
            try:
                process = subprocess.Popen(args, stdout=output, stderr=subprocess.STDOUT,
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                with httpx.Client(timeout=1, trust_env=False) as client:
                    for _ in range(300):
                        if process.poll() is not None:
                            break
                        try:
                            if client.get(endpoint + "/health", headers={"Authorization": f"Bearer {model.local_token}"}).is_success:
                                model.endpoint = endpoint
                                break
                        except httpx.RequestError:
                            pass
                        time.sleep(0.5)
                if not model.endpoint:
                    logger.warning("The local model did not become ready. See %s", output.name)
            except OSError as exc:
                logger.warning("Could not start the local model: %s", exc)
            yield
    finally:
        model.endpoint = None
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def typed_itinerary(latest, state):
    """Interpret trip requests and their destination/duration replies with the same workflow as the buttons."""
    step = state.get("current_step") or "start"
    text = latest.strip(" .!?")
    advice = (state.get("advice_context") or {}) if state.get("advice_active") else {}
    words = re.sub(r"\b(" + "|".join(COUNT_WORDS) + r")(?=[- ]+days?\b)", lambda m: str(COUNT_WORDS[m[0].lower()]), text, flags=re.I)
    words = re.sub(r"(\d)-days?\b", r"\1 days", words, flags=re.I)
    if step in {"itinerary_awaiting_days", "plan_itinerary"}:
        duration = re.fullmatch(r"(?:for |make it |let.s do |about )?(\d+)(?:\s*days?)?(?: please| instead)?", words, re.I)
        days = int(duration[1]) if duration else COUNT_WORDS.get(words.casefold())
        if days is not None:
            if not 1 <= days <= 365:
                return Turn(action="answer", text="How many days would you like to plan? Choose between 1 and 365.")
            return Turn(action="continue", text=f"{days} days")
    if SITE.search(text) or any(re.search(pattern, text, re.I) for pattern in BOOKING.values()):
        return None
    planning = PLAN_REQUEST.search(words)
    visiting = re.search(r"\b(?:(?:i|we)\s+(?:(?:want|wnat|would like|would love)(?:\s+to)?|(?:am|are) (?:planning|planing) to)|i.d like to)\s+(?:go to|travel to|visit)\s+", words, re.I)
    answering_city = step == "itinerary_awaiting_city"
    place = catalog_destination(text)
    idle = step in {"start", "general_qa", "plan_itinerary", "booking_confirmed", "hotel_booking_confirmed"}
    if not (planning or answering_city or visiting and (idle or advice) or place and idle and not advice):
        return None
    places = known_locations(words)
    if len(places) > 1:
        return None
    city = places[0]["name"] if places else None
    if not city:
        # A place outside the photo directory can still have an itinerary.
        target = words[visiting.end():] if visiting else ""
        if planning and not target:
            match = re.search(r"\b(?:to|for|in|visit)\s+(.+)$", words[planning.end():], re.I)
            target = match[1] if match else ""
        target = re.split(r"\s+(?:for|starting|tomorrow|today|on|with|please)\b", target, maxsplit=1, flags=re.I)[0].strip()
        if target and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+){0,4}", target) and target.lower() not in {"me", "us", "there", "it"}:
            city = target.title()
    if answering_city and not (city or planning or visiting):
        return None
    if answering_city and city:
        return Turn(action="continue", text=words, city=city)
    return Turn(action="itinerary", text=words, city=city or advice.get("destination"))


def understand(state):
    """Return a conversational answer or a normalized booking instruction, never a transaction."""
    latest = state["messages"][-1].content.strip()
    trip = typed_itinerary(latest, state)
    if trip:
        return trip
    shortcuts = {"book a flight", "book a hotel", "plan an itinerary", "payment done"}
    if latest.casefold() not in shortcuts and not latest.startswith("I would like to select ") and advice_request(latest, state):
        return Turn(action="recommend", text=latest)
    if model.mode == "booking rules":
        return None
    shortcuts.update(str(reply).casefold() for reply in (state.get("quick_replies") or []))
    if latest.casefold() in shortcuts or latest.startswith("I would like to select "):
        return None

    today = date.today()
    days = ", ".join((today + timedelta(days=i)).strftime("%a %Y-%m-%d") for i in range(8))
    options = [{k: o[k] for k in ("name", "airline_name", "flight_numbers", "departure_time", "arrival_time",
                                   "duration", "stops", "price", "price_per_night", "pricing", "amenities",
                                   "guest_rating") if k in o} for o in (state.get("options_to_show") or [])]
    context = {"step": state.get("current_step"), "flight": state.get("flight_params"),
               "hotel": state.get("hotel_params"), "offers": options,
               "offer_source": (state.get("hotel_result" if (state.get("current_step") or "").startswith("hotel_")
                                          else "flight_result") or {}).get("metadata", {}).get("source")}
    history = [{"role": "assistant" if m.type == "ai" else "user", "content": str(m.content)[:650]}
               for m in state["messages"][-9:-1]]
    user = {"role": "user", "content": latest[:5500]}
    if options and state.get("current_step") in {"flight_selecting", "hotel_selecting"}:
        # Decide whether an answer is wanted before exposing the model to booking actions.
        instruction = ("A traveler is viewing search results. Classify their latest message as JSON. "
                       "ask means they want information, advice or comparison, including which option "
                       "is cheapest or best. act means they have chosen an option, want a new search, "
                       "or request a change. An offer number on its own is a choice. "
                       "If unsure, use ask.")
        intent = OfferIntent.model_validate_json(model.complete(
            [{"role": "system", "content": instruction}, user], schema=OfferIntent.model_json_schema(), max_tokens=32))
        if intent.intent == "ask":
            instruction = ("You are Sanchari. Answer the traveler's question directly in their language. "
                           "Use the displayed offers below for comparisons. Quote the actual matching "
                           "price and fare class when relevant. Mock offers are sample prices. "
                           "Say when a requested detail is unavailable. A question alone does not "
                           "select, book, or change anything.\n" + json.dumps(context, ensure_ascii=False, default=str))
            return Turn(action="answer", text=model.complete([{"role": "system", "content": instruction}, *history, user]))
    catalog_hint = ""
    if re.search(r"\b(destinations?|places?|where (?:can|should|could)|recommend|suggest|catalog|directory)\b", latest, re.I):
        catalog_hint = f"The website lists {len(DESTINATIONS)} destinations. " + ", ".join(p["name"] for p in DESTINATIONS)
    prompt = f"""You are Sanchari, a conversational assistant that can also search flights, book hotels and plan itineraries.
Return one JSON object. Required keys are action and text. Optional keys are origin, destination, city, departure_date, return_date, check_in_date, check_out_date, journey_type, option_number, fare_class. Omit unknown fields.
Use action "recommend" for destination suggestions, requests for destination photos, or a suitable external booking website. Use it for follow-up requirements, choices and corrections to those suggestions. Put the request in text. Use action "answer" for general questions on ANY topic, greetings, questions about displayed offers, and other advice. Put a direct, helpful reply in text in the user's language. Usually answer in one to four sentences. Use recent turns to resolve pronouns and follow-ups. Ask one specific question when needed. Do not claim access to current schedules, weather or prices beyond the supplied offers. Never invent bookings or perform payments.
Use "flight", "hotel", or "itinerary" for requests to start that service. Use "continue" when the traveler supplies details requested in the active workflow. Use "edit_flight" for an explicit correction to an ongoing flight search. For these actions text is a concise English restatement of the latest user input, including every supplied detail. Use numerals for counts. It is an instruction for the booking system, NOT a reply. Extract only fields supplied or explicitly corrected by the traveler in this turn. For origin and destination copy the city or airport NAME from the user (e.g. "Mangalore", "Bangalore", "Goa"). Only use an airport code if the user wrote that code. Software looks up the codes. For hotels/itineraries use city names. For an explicit selection from displayed offers, use continue and its 1-based option_number; questions comparing prices alone are answer. For supplying an expected single value, text should contain just that value. If a place is ambiguous, ask instead of guessing. Dates must be YYYY-MM-DD. Journey type is "One Way" or "Round Trip" only if specified.
Examples: "Do I need a jacket there?" is answer. "get me from Paris to Rome by air" is flight. "somewhere to sleep in Pune" is hotel. "what about the train?" is a question, not a booking. "actually make Goa my destination" is edit_flight during a flight search.
Date reference starting today: {days}.
{catalog_hint}
Booking data: {json.dumps(context, ensure_ascii=False, default=str)[:3500]}"""
    messages = [{"role": "system", "content": prompt}, *history, user]
    turn = Turn.model_validate_json(model.complete(messages, schema=Turn.model_json_schema()))
    if turn.action == "hotel":
        instruction = ("Extract hotel search details as JSON. Use null for each missing value. "
                       "Copy the requested city. A length of stay gives nights only. "
                       "Only set check_in or check_out when the traveler specifies a calendar date "
                       "or a relative date such as tomorrow. Include its exact quote. "
                       "For 'a room in Lima for a couple of nights', city is Lima, nights is 2, "
                       "and both dates are null. Today and upcoming dates: " + days)
        stay = StayRequest.model_validate_json(model.complete(
            [{"role": "system", "content": instruction}, user], schema=StayRequest.model_json_schema()))
        
        def mentioned(when):
            return when.value if when and when.quote.casefold() in latest.casefold() else None

        return Turn(action="hotel", text=latest, city=stay.city, nights=stay.nights,
                    check_in_date=mentioned(stay.check_in), check_out_date=mentioned(stay.check_out))
    return turn
