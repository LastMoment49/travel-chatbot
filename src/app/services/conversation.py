"""Interpret trip requests for the built-in booking rules."""

import re
from dataclasses import dataclass
from typing import Literal

from app.services.destinations import catalog_destination
from app.services.trip_advice import BOOKING, COUNT_WORDS, PLAN_REQUEST, SITE, advice_request, known_locations


@dataclass(frozen=True)
class Turn:
    action: Literal["answer", "itinerary", "continue", "recommend"]
    text: str
    city: str | None = None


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
    latest = state["messages"][-1].content.strip()
    trip = typed_itinerary(latest, state)
    if trip:
        return trip
    shortcuts = {"book a flight", "book a hotel", "plan an itinerary", "payment done"}
    if latest.casefold() not in shortcuts and not latest.startswith("I would like to select ") and advice_request(latest, state):
        return Turn(action="recommend", text=latest)
    return None
