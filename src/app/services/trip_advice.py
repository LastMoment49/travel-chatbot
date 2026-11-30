"""Destination suggestions and outbound booking searches. All links are built locally."""
import json
import logging
import re
from calendar import month_abbr, month_name, day_name
from datetime import date, timedelta
from typing import Literal
from urllib.parse import quote, urlencode

from pydantic import BaseModel, Field

from app.services.destinations import DESTINATIONS, catalog_destination, normalized
from app.utils.airports import CITY_AIRPORTS

logger = logging.getLogger(__name__)

SITE = re.compile(r"\b(web\s?sites?|sites?|links?|platforms?|where (?:can|do|should) (?:i|we) (?:book|reserve)|where to book|book online)\b", re.I)
BOOKING = {
    "flight": r"\b(flights?|airfare|airlines?|fly|plane tickets?|by air)\b",
    "home": r"\b(apartments?|villas?|entire (?:home|place)|vacation rentals?|airbnb)\b",
    "stay": r"\b(hotels?|hostels?|stays?|lodging|rooms?|accommodation|homestays?)\b",
    "activity": r"\b(activities|tours?|attraction tickets?|excursions?)\b",
}
CATEGORIES = {
    "Coast": r"\b(beach(?:es)?|coast(?:al)?|seaside|surfing)\b",
    "Nature": r"\b(nature|mountains?|hills?|wildlife|hiking|trekking|forests?)\b",
    "Culture": r"\b(culture|cultural|heritage|palaces?|temples?|museums?|history)\b",
}
INTERESTS = {
    r"\b(wildlife|safari|animals?|birdwatching)\b": ("national park", "giraffe", "forest"),
    r"\b(hills?|mountains?|hiking|trekking)\b": ("hill", "mountain", "peak", "sarangkot", "harder kulm", "thiksey", "eravikulam"),
    r"\b(temples?|shrines?)\b": ("temple", "shrine", "angkor wat", "wat ", "fushimi", "sensō-ji"),
    r"\b(palaces?|castles?)\b": ("palace", "castle", "mahal", "fort"),
    r"\b(lakes?|backwaters?)\b": ("lake", "backwater"),
}
REGIONS = {normalized(value): value for p in DESTINATIONS for value in (p.get("region"), p["country"]) if value}
REGIONS.update({"usa": "United States", "uk": "United Kingdom", "uae": "United Arab Emirates", "turkey": "Türkiye"})
ORDINALS = {"first": 0, "second": 1, "third": 2}
ISO = r"\b\d{4}-\d{2}-\d{2}\b"
COUNT_WORDS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))
PLAN_REQUEST = re.compile(
    r"\b(?:plan(?:ning|ing)?\s+(?:(?:an?|my|our|the|another|new|\d+[- ]days?)\s+)*(?:trip|holiday|vacation|itinerary)"
    r"|plan\s+atrip|(?:make|create|build|prepare|give me)\s+(?:me\s+)?(?:a |an |my |our )?(?:travel |trip )?(?:plan|plain|itinerary))\b"
    r"|^(?:please\s+)?(?:plan|trip|itinerary)(?:\s+please)?[.!?]*$", re.I)
BOOK_REQUEST = re.compile(r"(?:(?:yes[, ]+|please |(?:i|we) (?:want|wnat|would like) to )?book(?: it| that| this| now| online)?(?: please)?)[.!?]*", re.I)
ACCEPT_SITE = re.compile(r"(?:yes|yep|yeah|sure|ok(?:ay)?|please do)(?:[, ]+please)?[.!?]*", re.I)
DECLINE_SITE = re.compile(r"(?:no|nope|not|not now|no thanks|no thank you|maybe later)[.!?]*", re.I)
MONTHS = {name.lower(): n for names in (month_name, month_abbr) for n, name in enumerate(names) if n}


def travel_dates(text):
    """Read calendar days in message order, including dates without a year."""
    months = "|".join(sorted(MONTHS, key=len, reverse=True))
    weekdays = "|".join(day_name).lower()
    day = r"\d{1,2}(?:st|nd|rd|th)?"
    pattern = rf"{ISO}|\b(?:{day}\s+(?:{months})|(?:{months})\s+{day})(?:,?\s+\d{{4}})?\b|\b(?:today|tomorrow|next (?:{weekdays}))\b"
    today = date.today()
    found = []
    for match in re.finditer(pattern, text.lower()):
        value = match[0]
        try:
            if re.fullmatch(ISO, value):
                found.append(date.fromisoformat(value))
            elif value in ("today", "tomorrow"):
                found.append(today + timedelta(days=int(value == "tomorrow")))
            elif value.startswith("next "):
                weekday = list(day_name).index(value[5:].capitalize())
                found.append(today + timedelta(days=(weekday - today.weekday()) % 7 or 7))
            else:
                month = next(MONTHS[k] for k in re.findall(r"[a-z]+", value) if k in MONTHS)
                numbers = [int(x) for x in re.findall(r"\d+", value)]
                result = date(numbers[1] if len(numbers) == 2 else today.year, month, numbers[0])
                if len(numbers) == 1 and result < today:
                    result = result.replace(year=result.year + 1)
                found.append(result)
        except ValueError:
            continue
    return found


def match_words(text, word):
    return re.search(r"(?<!\w)" + re.escape(normalized(word)) + r"(?!\w)", normalized(text))


def advice_request(text, state):
    if text in {"Suggest places", "Find a booking website", "Hotel websites", "Flight websites", "Activity websites"}:
        return True
    if SITE.search(text) and (state.get("current_step") or re.search(r"\b(book\w*|reserv\w*|stay|hotel|flight|tour|travel|trip)\b", text, re.I)):
        return True
    if BOOK_REQUEST.fullmatch(text):
        return True
    if state.get("advice_active"):
        awaiting = (state.get("advice_context") or {}).get("awaiting")
        if awaiting == "offer_site" and (ACCEPT_SITE.fullmatch(text) or DECLINE_SITE.fullmatch(text)):
            return True
        if awaiting == "service" and any(re.search(p, text, re.I) for p in BOOKING.values()):
            return True
        if SITE.search(text) or re.search(r"\b(first|second|third) (one|place|option)\b", text, re.I):
            return True
        if not re.search(r"[?]|\b(book a flight|book a hotel|itinerary|what|why|how|explain|tell me)\b", text, re.I):
            if awaiting in {"origin", "destination"} and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+){0,3}", text):
                return True
            if awaiting == "guests" and (text.isdigit() or text.lower() in COUNT_WORDS):
                return True
            if known_locations(text) or travel_dates(text) or re.search(
                    r"\b(adults?|children|kids?|nights?|budget|hotels?|apartments?|flights?|tours?|tomorrow)\b|[₹$€£]|\d{4}-\d\d-\d\d", text, re.I):
                return True
    if re.search(r"\b(recommend|suggest)\b", text, re.I) and any(re.search(p, text, re.I) for p in BOOKING.values()):
        return True
    discovery = re.search(r"\b(suggest\w*|recommend\w*|show|ideas?|where|photos?|images?|pictures?)\b", text, re.I)
    travel = re.search(r"\b(places?|destinations?|visit|travel|trips?|vacations?|holidays?|getaways?|beaches|weekend|where (?:should|can|could) (?:we|i) go)\b", text, re.I)
    return bool(discovery and (travel or any(match_words(text, p["name"]) for p in DESTINATIONS)
                               and re.search(r"\b(photos?|images?|pictures?)\b", text, re.I)))


class AdviceDetails(BaseModel):
    # Fields describe the latest turn only. Picks can be inferred using preferences.
    destination: str | None = None
    origin: str | None = None
    region: str | None = None
    service: Literal["stay", "home", "flight", "activity"] | None = None
    start: date | None = None
    end: date | None = None
    nights: int | None = Field(default=None, ge=1, le=365)
    adults: int | None = Field(default=None, ge=1, le=50)
    children: int | None = Field(default=None, ge=0, le=20)
    picks: list[str] = Field(default_factory=list, max_length=3)


def known_locations(text):
    return [p for p in DESTINATIONS if any(match_words(text, name) for name in [p["name"], *p.get("aliases", [])])]


def active_trip(state):
    step = state.get("current_step") or ""
    hotel = state.get("hotel_params") or {}
    flight = state.get("flight_params") or {}
    if step.startswith(("hotel_", "itinerary_")) or step == "plan_itinerary":
        return {"destination": hotel.get("city"), "start": hotel.get("check_in_date"), "end": hotel.get("check_out_date"),
                "service": "stay" if step.startswith("hotel_") else None}
    if flight and step not in ("", "general_qa", "start"):
        def city(code):
            return next((p["name"] for p in DESTINATIONS if CITY_AIRPORTS.get(normalized(p["name"])) == code and code), code)
        return {"destination": city(flight.get("destination")), "origin": city(flight.get("origin")),
                "start": flight.get("departure_date"), "end": flight.get("return_date"), "service": "flight"}
    return {}


def interpret(text, previous, candidates, model):
    if not model or catalog_destination(text) or text in {"Suggest places", "Find a booking website", "Hotel websites", "Flight websites", "Activity websites"}:
        return AdviceDetails()
    catalog = [p["name"] + " (" + p["country"] + "; " + ", ".join(p["highlights"]) + ")" for p in candidates]
    prompt = ("Extract only travel details explicitly supplied in the LATEST message. JSON, omit unknowns. "
              "destination is a specific city or island the user chose, never a suggestion. A country/state is region. "
              "origin is the departure city. service is stay, home (entire apartment/villa), flight or activity, only if requested. "
              "Normalize actual dates relative to today " + date.today().isoformat() + ". Do not infer dates or occupancy. "
              "For a discovery request, picks are up to three catalog destinations matching ALL requirements, especially interests. "
              "For example for 'beaches in India' leave destination empty. For 'a hotel site for Goa' destination is Goa. "
              "Prior requirements and ordered suggestions: " + json.dumps(previous, ensure_ascii=False) +
              "\nAvailable places: " + " | ".join(catalog))
    try:
        return AdviceDetails.model_validate_json(model.complete(
            [{"role": "system", "content": prompt}, {"role": "user", "content": text[:4500]}],
            schema=AdviceDetails.model_json_schema(), max_tokens=300))
    except Exception as exc:
        logger.warning("Could not interpret travel preferences (%s)", type(exc).__name__)
        return AdviceDetails()


def booking_website(city, country, brief):
    service = brief["service"]
    location = ", ".join(dict.fromkeys(filter(None, (city, country))))
    start, end = brief.get("start"), brief.get("end")
    adults, children = brief.get("adults"), brief.get("children")
    money, currency = brief.get("budget"), brief.get("currency")
    nightly = money and brief.get("nightly") and currency
    if service == "flight":
        terms = ["Flights from", brief["origin"], "to", location, start, ("return " + end) if end else None,
                 f"for {adults} adults" if adults else None, f"and {children} children" if children else None]
        base, params = "https://www.google.com/travel/flights", {"q": " ".join(filter(None, terms))}
        name, reason = "Google Flights", "Compare routes and fares, then choose an airline or booking partner."
    elif service == "home":
        base = "https://www.airbnb.com/s/" + quote(location, safe="") + "/homes"
        params = {"checkin": start, "checkout": end, "adults": adults, "children": children,
                  "price_max": money if nightly else None, "currency": currency if nightly else None}
        name, reason = "Airbnb", "Compare homes and apartments and check the space and total price."
    elif service == "activity":
        base, params = "https://www.getyourguide.com/s/", {"q": city, "date_from": start, "date_to": end}
        name, reason = "GetYourGuide", "Compare local tours, entry tickets and cancellation terms."
    else:
        base = "https://www.booking.com/searchresults.html"
        params = {"ss": location, "checkin": start, "checkout": end, "group_adults": adults, "group_children": children,
                  "selected_currency": currency, "nflt": f"price={currency}-min-{money}-1" if nightly else None}
        name, reason = "Booking.com", "Compare stays and check the room price and cancellation terms."
    query = urlencode({k: v for k, v in params.items() if v is not None})
    return {"name": name, "url": base + ("?" + query if query else ""), "reason": reason}


def apply_budget(brief, text):
    number = r"([\d][\d,]*(?:\.\d+)?)\s*(k\b)?"
    amount = re.search(r"(₹|\brs\.?|\brupees?|\binr|\busd|\$|€|\beur|£|\bgbp)\s*" + number, text, re.I)
    suffix = re.search(number + r"\s*(inr|rupees?|rs\.?|usd|eur|gbp)\b", text, re.I)
    if amount or suffix:
        units = {"₹":"INR", "rs":"INR", "inr":"INR", "rupee":"INR", "rupees":"INR", "$":"USD", "usd":"USD", "€":"EUR", "eur":"EUR", "£":"GBP", "gbp":"GBP"}
        unit, value, thousands = amount.groups() if amount else (suffix[3], suffix[1], suffix[2])
        upper = re.match(r"\s*(?:[-–]|to)\s*(?:₹|rs\.?|inr|usd|\$|€|eur|£|gbp)?\s*" + number,
                         text[(amount or suffix).end():], re.I)
        if upper:
            value, thousands = upper.groups()
        brief["budget"] = int(float(value.replace(",", "")) * (1000 if thousands else 1))
        brief["currency"] = units[unit.lower().rstrip(".")]
        brief["nightly"] = bool(re.search(r"(per|a|each|/)\s*night|nightly", text, re.I))


def build_advice(state, model):
    text = state["messages"][-1].content.strip()
    previous = dict(state.get("advice_context") or {}) if state.get("advice_active") else {}
    brief = previous.copy() if previous else {k: v for k, v in active_trip(state).items() if v}
    booking = bool(BOOK_REQUEST.fullmatch(text) or SITE.search(text) or previous.get("booking"))
    if previous.get("awaiting") == "offer_site" and ACCEPT_SITE.fullmatch(text):
        booking = True
    if previous.get("awaiting") == "offer_site" and DECLINE_SITE.fullmatch(text):
        return {"conversation_only": True, "final_response": "What else would you like to explore?", "quick_replies": ["Suggest places"]}
    service = next((k for k, pattern in BOOKING.items() if re.search(pattern, text, re.I)), None)
    category = next((k for k, pattern in CATEGORIES.items() if re.search(pattern, text, re.I)), None)
    region = next((REGIONS[k] for k in sorted(REGIONS, key=len, reverse=True) if match_words(text, k)), None)
    named = known_locations(text)
    region = region if not any(normalized(p["name"]) == normalized(region or "") for p in named) else None
    changed_area = region and region != brief.get("region")
    if changed_area or (category and not named):
        brief.pop("destination", None)
        brief.pop("shortlist", None)
    if region:
        brief["region"] = region
    if category:
        brief["category"] = category
        brief.pop("interests", None)
    for pattern, words in INTERESTS.items():
        if re.search(pattern, text, re.I):
            brief["interests"] = words
            break
    candidates = [p for p in DESTINATIONS if (not brief.get("region") or brief["region"] in (p.get("region"), p["country"]))
                  and (not brief.get("category") or brief["category"] == p["category"])]
    details = interpret(text, brief, candidates, model)
    if not region and details.region and match_words(text, details.region):
        brief["region"] = REGIONS.get(normalized(details.region), details.region)
        candidates = [p for p in candidates if brief["region"] in (p.get("region"), p["country"])]
    if details.origin and match_words(text, details.origin):
        brief["origin"] = details.origin
    from_city = re.search(r"\bfrom\s+([A-Za-z][A-Za-z .'-]*?)\s+to\b", text, re.I)
    if from_city:
        brief["origin"] = from_city[1].strip()
    if brief.get("origin"):
        named = [p for p in named if not any(normalized(n) == normalized(brief["origin"]) for n in [p["name"], *p.get("aliases", [])])]
    chosen = next((p["name"] for p in named), None)
    if not chosen and details.destination and match_words(text, details.destination) and normalized(details.destination) != normalized(brief.get("region") or ""):
        chosen = details.destination
    if previous.get("awaiting") == "origin" and not from_city:
        if not brief.get("origin"):
            brief["origin"] = chosen or (text.strip(" .") if len(text.split()) <= 5 else None)
        chosen = None
    if not chosen and previous.get("awaiting") == "destination" and not region and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+){0,3}", text):
        chosen = text.strip()
    ordinal = re.search(r"\b(first|second|third)(?:\s+(?:one|place|option))?\b", text, re.I)
    if ordinal and previous.get("shortlist"):
        index = ORDINALS[ordinal[1].lower()]
        if index < len(previous["shortlist"]):
            chosen = previous["shortlist"][index]
    if len(named) > 1 and not ordinal:
        chosen = None
        brief.pop("destination", None)
    if chosen:
        brief["destination"] = chosen
    if service:
        brief["service"] = service
    elif details.service and not brief.get("service") and previous.get("awaiting") == "service":
        brief["service"] = details.service
    if service and (previous.get("booking") or re.search(r"\b(book|compare|find|recommend|suggest)\b", text, re.I)):
        booking = True
    brief["booking"] = booking
    brief.pop("awaiting", None)
    dates = travel_dates(text)
    has_date = bool(dates or re.search(r"\b(today|tomorrow|next|january|february|march|april|may|june|july|august|september|october|november|december|mon|tue|wed|thu|fri|sat|sun)\w*\b|\d[/.-]\d", text, re.I))
    if has_date:
        start = dates[0] if dates else details.start
        end = dates[1] if len(dates) > 1 else details.end
        if start:
            if start.isoformat() != brief.get("start"):
                brief.pop("end", None)
            brief["start"] = start.isoformat()
        if end:
            brief["end"] = end.isoformat()
    counts = re.sub(r"\b(" + "|".join(COUNT_WORDS) + r")\b", lambda m: str(COUNT_WORDS[m[0].lower()]), text, flags=re.I)
    counts = re.sub(r"\b(?:a )?couple of\b", "2", counts, flags=re.I)
    for field, pattern in (("adults", r"(\d+)\s*(?:adults?|travell?ers?|guests?|people|persons?)\b"),
                           ("children", r"(\d+)\s*(?:children|kids?|child)\b"), ("nights", r"(\d+)\s*nights?\b")):
        match = re.search(pattern, counts, re.I)
        value = int(match[1]) if match else getattr(details, field)
        if value is not None and (match or re.search(r"\b(two|three|four|five|six|one|couple|solo|alone|just me|both of us)\b", text, re.I)):
            brief[field] = value
    if previous.get("awaiting") == "guests" and re.fullmatch(r"[1-9]\d?", counts):
        brief["adults"] = int(counts)
    if brief.get("start") and brief.get("nights") and (not brief.get("end") or re.search(r"\bnights?\b", text, re.I) and len(dates) < 2):
        brief["end"] = (date.fromisoformat(brief["start"]) + timedelta(days=brief["nights"])).isoformat()
    apply_budget(brief, text)

    def reply(message, cards=None, replies=None):
        return {"conversation_only": True, "advice_active": True, "advice_context": brief, "final_response": message,
                "suggestions": cards or [], "quick_replies": replies or [], "followup_message": None, "followup_quick_replies": []}

    dest = brief.get("destination")
    picks = [p for name in details.picks if (p := catalog_destination(name)) and p in candidates]
    if not picks and brief.get("interests"):
        picks = [p for p in candidates if any(word in " ".join(p["highlights"]).lower() for word in brief["interests"])]
    else:
        picks = picks or candidates
    picks = list({p["name"]: p for p in picks}.values())[:3]
    if len(named) > 1 and not ordinal:
        picks = named[:3]
    elif dest:
        picks = [catalog_destination(dest) or {"name": dest, "country": "", "highlights": []}]
    elif previous.get("shortlist") and booking and not changed_area and not category:
        picks = [p for n in previous["shortlist"] if (p := catalog_destination(n))]
    elif booking and not (brief.get("region") or category or previous.get("shortlist")):
        picks = []
    cards = [{"destination": p["name"], "detail": " · ".join(p["highlights"][:2])} for p in picks]
    brief["shortlist"] = [p["name"] for p in picks]
    if booking:
        if not brief.get("service"):
            brief["awaiting"] = "service"
            return reply("What would you like to book for this trip?", cards, ["Hotel websites", "Flight websites", "Bus options", "Cab options", "Activity websites"])
        if not picks:
            brief["awaiting"] = "destination"
            return reply("Where would you like to go? You can also tell me your dates, group size and budget.")
        if brief["service"] == "flight" and not brief.get("origin"):
            brief["awaiting"] = "origin"
            return reply("Which city or airport will you fly from?", cards)
        end = brief.get("end")
        if brief.get("start") and (brief["start"] < date.today().isoformat() or end and (
            end < brief["start"] or end == brief["start"] and brief["service"] in {"stay", "home"})):
            brief.pop("start", None)
            brief.pop("end", None)
            return reply("What upcoming dates should I use for this search?", cards)
        for card, place in zip(cards, picks):
            card["website"] = booking_website(place["name"], place["country"], brief)
        filters = []
        if brief.get("start"):
            filters.append(brief["start"] + (" to " + brief["end"] if brief.get("end") else ""))
        if brief.get("adults"):
            filters.append(f"{brief['adults']} adult" + ("s" if brief["adults"] != 1 else ""))
        if brief.get("children"):
            filters.append(f"{brief['children']} " + ("child" if brief["children"] == 1 else "children"))
        if brief.get("budget"):
            filters.append(f"{brief['currency']} {brief['budget']:,}" + (" per night" if brief.get("nightly") else " budget"))
        summary = " Your requirements include " + ", ".join(filters) + "." if filters else ""
        question = ""
        if not brief.get("start"):
            brief["awaiting"] = "dates"
            question = " What dates should I use to narrow the search?"
        elif not brief.get("adults"):
            brief["awaiting"] = "guests"
            question = " How many people are traveling?"
        return reply(f"I’d use {cards[0]['website']['name']} for this trip.{summary} Check current prices and availability on the site.{question}", cards)
    if not cards:
        return reply("I couldn’t find a matching photo in the destination directory. Which other region or type of place would you like to explore?")
    names = ", ".join(p["name"] for p in picks)
    theme = {"Coast": "coastal places", "Nature": "nature destinations", "Culture": "cultural destinations"}.get(brief.get("category"), "places")
    area = " in " + brief["region"] if brief.get("region") else ""
    intro = f"For {theme}{area}, take a look at {names}." if not dest else f"Here’s a closer look at {dest}."
    if len(cards) == 1:
        brief["awaiting"] = "offer_site"
    return reply(intro + " " + ("Which place would you like to explore or book?" if len(cards) > 1 else "Would you like a booking website for this trip?"),
                 cards, ["Find a booking website"])
