"""Place maps, road directions and road transport searches for Sanchari chat."""
import re
from datetime import date
from functools import lru_cache
from urllib.parse import quote, urlencode

import geonamescache
import httpx

from app.services.destinations import catalog_destination, normalized
from app.services.trip_advice import COUNT_WORDS, ORDINALS, PLAN_REQUEST, active_trip, apply_budget, known_locations, travel_dates


BY_CAR = r"(?:by|through|via|in|with|using)\s+(?:(?:a|the|my|our)\s+)?(?:own\s+)?car"
CAR_TRAVEL = rf"(?:{BY_CAR}|(?:take|taking)\s+(?:a|the|my|our)\s+car)"
MODE = {
    "bus": r"\b(bus(?:es)?|redbus|coach(?:es)?|sleeper bus)\b",
    "cab": r"\b(cabs?|taxis?|uber|ola cab)\b",
    "drive": rf"\b(?:driv(?:e|ing)|self[- ]drive|{CAR_TRAVEL}|car route|directions?)\b|^car[.!?]*$",
    "road": r"\b(road(?:[- ]?(?:trips?|transport|travel|routes?|map))?|overland|route (?:from|to|between)|how (?:do|can) (?:i|we) get from)\b",
}
MAP = re.compile(r"\b(maps?|where is|where exactly is|location of)\b", re.I)
OTHER = re.compile(r"\b(flights?|hotels?|itinerary|apartments?|restaurants?|suggest places|payment)\b", re.I)
DISTANCE_WORD = r"dista*nces?"
DISTANCE_UNIT = r"(?:kms?|kilomet(?:er|re)s?)"
DISTANCE = re.compile(
    rf"\b(?:{DISTANCE_WORD}|how\s+far|how\s+many\s+{DISTANCE_UNIT}|in\s+(?:the\s+)?{DISTANCE_UNIT})\b"
    rf"|^{DISTANCE_UNIT}[.!?]*$", re.I)
FILLER = re.compile(
    rf"\b(?:(?:(?:going|travell?ing)\s+)?{CAR_TRAVEL}\b"
    rf"|in\s+(?:the\s+)?{DISTANCE_UNIT}\b"
    r"|tomorrow|today|next |please\b|for \d|for (?:one|two|three|four|five|six)\b|by (?:road|bus|cab|taxi)"
    r"|on (?:a |the )?(?:bus|map)|by driving|under |with |instead\b|show me|on \d"
    r"|on (?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\d{4}-\d{2}-\d{2})", re.I)
ROAD_REPLIES = ["Driving directions", "Bus options", "Cab options"]
CITY_ALIASES = {"bantwal": "Bantvāl"}
BUS_NAMES = {"Bengaluru": "Bangalore", "Mangaluru": "Mangalore", "Mysuru": "Mysore",
             "Puducherry": "Pondicherry", "New Delhi": "Delhi", "Coorg": "Madikeri"}


@lru_cache(maxsize=1)
def city_index():
    directory = geonamescache.GeonamesCache()
    countries = directory.get_countries()
    by_name = {}
    for city in directory.get_cities().values():
        by_name.setdefault(normalized(city["name"]), []).append(city)
    return by_name, countries


def pin(name, country_hint=None):
    place = catalog_destination(name)
    if place:
        return {"name": place["name"], "label": place.get("mapCenter", place["name"]),
                "country": place["country"], "point": place["coordinates"]}
    by_name, countries = city_index()
    parts = [p.strip() for p in name.split(",", 1)]
    alias = CITY_ALIASES.get(normalized(parts[0]))
    matches = by_name.get(normalized(alias or parts[0]), [])
    hint = parts[1] if len(parts) == 2 else country_hint
    if hint:
        local = [c for c in matches if normalized(hint) in (normalized(countries[c["countrycode"]]["name"]), c["countrycode"].lower())]
        matches = local if len(parts) == 2 or local else matches
    if len(matches) == 1:
        c = matches[0]
        name = parts[0].title() if alias else c["name"]
        return {"name": name, "label": name, "country": countries[c["countrycode"]]["name"],
                "point": [c["latitude"], c["longitude"]]}
    return {"name": name, "label": name, "country": "", "point": None}


@lru_cache(maxsize=192)
def driving_route(start, end):
    # OSRM expects longitude first; Leaflet uses latitude first.
    coords = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in (start, end))
    response = httpx.get(f"https://routing.openstreetmap.de/routed-car/route/v1/driving/{coords}",
                         params={"overview": "simplified", "geometries": "geojson"},
                         headers={"User-Agent": "SanchariTravelPlanner/1.0"}, timeout=5)
    if response.status_code == 400 and response.json().get("code") in {"NoRoute", "NoSegment"}:
        return None
    response.raise_for_status()
    route = response.json()["routes"][0]
    points = route["geometry"]["coordinates"]
    # Bound the size of each saved chat card, including long cross-country trips.
    step = max(1, (len(points) + 238) // 240)
    line = [[round(lat, 5), round(lon, 5)] for lon, lat in points[:-1:step] + points[-1:]]
    return {"line": line, "km": round(route["distance"] / 1000, 1), "minutes": max(1, round(route["duration"] / 60))}


def place_text(value):
    if not value:
        return None
    value = FILLER.split(value, 1)[0].split("?", 1)[0].split("!", 1)[0].strip(" ,.:;-")
    value = re.sub(r"[.,]?\s+(?:and|by|via|with)$", "", value, flags=re.I)
    value = re.sub(r"^(?:i(?:'m| am) (?:in|at)|i'm leaving from|leaving from|leaving|the city of|a map of|from|to)\s+", "", value, flags=re.I)
    if (not value or len(value) > 90 or len(value.split()) > 8
            or re.search(r"\b(?:it|there|their|me|the route|book|how|what|show|can|map|drive|travel|want|need|would|going|go)\b", value, re.I)
            or re.fullmatch(r"(?:the )?(?:first|second|third)(?: one| place| option)?", value, re.I)
            or value.lower() in {"bus", "cab", "taxi", "car", "please", "okay", "yes", "no", "hi", "hello", "driving directions"}
            or not any(c.isalpha() for c in value)):
        return None
    place = catalog_destination(value) or catalog_destination(re.sub(r"^the\s+", "", value, flags=re.I))
    return place["name"] if place else value


def read_endpoints(text):
    # Delimit each endpoint by the other preposition, regardless of their order.
    parts = re.split(r"\b(from|to)\s+|\s*(→|->)\s*", text, flags=re.I)
    origin = destination = None
    for idx in range(1, len(parts), 3):
        marker = (parts[idx] or parts[idx + 1]).lower()
        value = place_text(parts[idx + 2])
        if marker == "from":
            origin = value or origin
        elif value:
            destination = value
            if not origin and idx == 1:
                left = re.sub(
                    rf"^(?:(?:show|find|book|plan|get|tell|calculate|a|the|me|{DISTANCE_WORD}|bus(?:es)?|cabs?|taxis?|drive|route|road|trip|map|directions|between|tickets?|options?|transport|coach(?:es)?|sleeper)\s+)+",
                    "", parts[0].strip() + " ", flags=re.I)
                origin = place_text(left)
    between = re.search(r"\bbetween\s+(.+?)\s+and\s+(.+)", text, re.I)
    if between:
        origin, destination = place_text(between[1]), place_text(between[2])
    return origin, destination


def transport_site(mode, origin, dest, day):
    a, b = origin["name"], dest["name"]
    if mode == "cab":
        params = {"action": "setPickup"}
        for prefix, p in (("pickup", origin), ("dropoff", dest)):
            params[f"{prefix}[formatted_address]"] = ", ".join(filter(None, [p["label"], p["country"]]))
            if p["point"]:
                params[f"{prefix}[latitude]"], params[f"{prefix}[longitude]"] = p["point"]
        return {"name": "Uber", "url": "https://m.uber.com/ul/?" + urlencode(params),
                "reason": "Check pickup, vehicle availability and the fare in Uber."}
    if mode != "bus":
        return None
    if origin["country"] == dest["country"] == "India":
        first, last = [quote(BUS_NAMES.get(n, n).lower().replace(" ", "-"), safe="") for n in (a, b)]
        url = f"https://www.redbus.in/bus-tickets/{first}-to-{last}"
        if day:
            url += "?" + urlencode({"onward": date.fromisoformat(day).strftime("%d-%b-%Y")})
        return {"name": "redBus", "url": url, "reason": "Check the travel date, boarding points, seats and current bus fares."}
    return {"name": "Rome2Rio", "url": "https://www.rome2rio.com/map/" + "/".join(
        quote(", ".join(filter(None, (p["name"], p["country"]))), safe="") for p in (origin, dest)),
            "reason": "Look for coach connections and follow the operator’s link for schedules and tickets."}


def road_turn(state):
    text = state["messages"][-1].content.strip()
    saved_road = state.get("road_context") or {}
    old = saved_road if state.get("road_active") else {}
    mode = next((key for key, pattern in MODE.items() if re.search(pattern, text, re.I)), None)
    wants_map = bool(MAP.search(text))
    wants_distance = bool(DISTANCE.search(text))
    if not mode and not wants_map and PLAN_REQUEST.search(text):
        return None
    if OTHER.search(text) and not wants_map and (not mode or re.search(r"\b(?:near|opposite|beside) (?:the |a )?(bus|road|taxi)\b", text, re.I)):
        return None
    advice = (state.get("advice_context") or {}) if state.get("advice_active") else {}
    waiting = old.get("awaiting")
    dates = travel_dates(text)
    date_update = bool(old and dates)
    if not (mode or wants_map or wants_distance or waiting or date_update or old and re.search(r"[₹$€£]|\b(?:inr|budget|instead|from|to|seats?|people|travelers?|travellers?|passengers?|adults?|book (?:it|that)|booking website)\b", text, re.I)):
        return None
    if not mode and not wants_map and not wants_distance and waiting and re.search(r"\b(why|how|what is|explain|suggest|recommend|payment|hello)\b", text, re.I):
        return None
    prior = old or advice or active_trip(state)
    show_distance = wants_distance or (not mode and not wants_map and old.get("awaiting_distance", False))
    names = known_locations(text)
    location_request = re.search(r"\b(?:map (?:of|for)|where is|location of|(.+?) on (?:a |the )?map)\s*(.*)", text, re.I)
    map_name = None
    if location_request:
        if location_request[1]:
            map_name = re.sub(r"^(?:please\s+)?(?:show|find|give|put|locate)(?: me)?\s+", "", location_request[1], flags=re.I)
        else:
            map_name = location_request[2]
    if wants_map and (not mode or mode == "road" and location_request):
        mode = "map" if (names or map_name or not old.get("origin")) else old.get("mode", "map")
    mode = mode or old.get("mode") or "map"
    if mode == "map" and show_distance:
        mode = "drive"
    origin, dest = prior.get("origin"), prior.get("destination")
    a, b = read_endpoints(text)
    if wants_distance and a and not b:
        reverse = re.search(r"\bhow far\s+(?:(?:is|are)\s+)?(.+?)\s+from\b", text, re.I)
        if reverse:
            b = place_text(reverse[1])
    if mode == "map" and a and b:
        mode = "drive"
    if mode == "map":
        origin = None
    ordinal = re.search(r"\b(first|second|third)\b", text, re.I)
    shortlist = advice.get("shortlist") or []
    if ordinal and ORDINALS[ordinal[1].lower()] < len(shortlist):
        b = shortlist[ORDINALS[ordinal[1].lower()]]
    if a and not b and names:
        other = [p["name"] for p in names if p["name"] != a]
        if len(other) == 1:
            b = other[0]
    if not a and not b:
        value = place_text(map_name)
        if map_name and len(names) == 1 and re.fullmatch(r"where .+ is", map_name, re.I):
            value = names[0]["name"]
        if not value and len(names) == 1:
            value = names[0]["name"]
        if not value and waiting in {"origin", "destination"} and not (mode != old.get("mode") or wants_map or wants_distance or date_update):
            value = place_text(text)
        if waiting == "origin" and not map_name:
            a = value
        elif value:
            b = value
    origin, dest = a or origin, b or dest
    if not dest and len(shortlist) == 1 and not a:
        dest = shortlist[0]
    # An itinerary can take over the conversation while the previous road route is still relevant.
    if mode == "drive" and not origin and dest and saved_road.get("origin") and saved_road.get("destination"):
        if normalized(place_text(dest) or dest) == normalized(place_text(saved_road["destination"]) or saved_road["destination"]):
            origin = saved_road["origin"]
    day = dates[0].isoformat() if dates else prior.get("start")
    counts = re.sub(r"\b(" + "|".join(COUNT_WORDS) + r")\b", lambda m: str(COUNT_WORDS[m[0].lower()]), text, flags=re.I)
    group = re.search(r"\b(\d{1,2})\s*(?:adults?|people|passengers?|travell?ers?|seats?)\b", counts, re.I)
    travelers = int(group[1]) if group else prior.get("travelers") or prior.get("adults")
    road = {"mode": mode, "origin": origin, "destination": dest, "start": day, "travelers": travelers}
    if old.get("budget"):
        road.update(budget=old["budget"], currency=old["currency"])
    apply_budget(road, text)

    def reply(message, cards=None, choices=None, need=None):
        road["awaiting"] = need
        if show_distance and need in {"origin", "destination"}:
            road["awaiting_distance"] = True
        context = {**advice, "origin": road["origin"], "destination": road["destination"], "start": road["start"],
                   "shortlist": [road["destination"]] if road["destination"] else shortlist}
        context.pop("awaiting", None)
        return {"conversation_only": True, "road_active": True, "road_context": road, "advice_active": True,
                "advice_context": context, "final_response": message, "suggestions": cards or [],
                "quick_replies": choices or [], "followup_message": None, "followup_quick_replies": []}

    if mode == "map" and not dest:
        return reply("Which place would you like to see on the map?", choices=shortlist, need="destination")
    if mode != "map" and not origin:
        if show_distance:
            question = f"Where are you starting from for your trip to {dest}?" if dest else "Which city or town are you starting from?"
            return reply(question, need="origin")
        if mode == "drive":
            question = f"Where will you start your drive to {dest}?" if dest else "Where will you start your drive?"
            return reply(f"Got it, you’re going by car. {question}", need="origin")
        return reply(f"Where will you start your trip to {dest}?" if dest else "Which city or town are you starting from?", need="origin")
    if not dest:
        return reply(f"Where would you like to go from {origin}?", choices=shortlist, need="destination")
    if origin and normalized(origin) == normalized(dest) and mode != "map":
        road["destination"] = None
        return reply(f"Which stop or address in {dest} are you traveling to?", need="destination")
    destination = pin(dest)
    start = pin(origin, destination["country"]) if origin and mode != "map" else None
    if start and not destination["point"] and start["country"]:
        destination = pin(dest, start["country"])
    if start:
        origin, dest = start["name"], destination["name"]
        road.update(origin=origin, destination=dest)
    place = catalog_destination(dest)
    card = {"destination": destination["name"], "detail": " · ".join(place["highlights"][:2]) if place else "",
            "map": {"destination": destination, "origin": start, "mode": mode}}
    if not start:
        return reply(f"Here’s the map for {dest}.", [card], ROAD_REPLIES)
    if not show_distance and day and day < date.today().isoformat() and mode in {"bus", "cab"}:
        road["start"] = None
        return reply("Which upcoming date should I use for this trip?", [card], ["Today", "Tomorrow"], "date")
    route = None
    if start["point"] and destination["point"]:
        try:
            route = driving_route(tuple(start["point"]), tuple(destination["point"]))
            card["map"]["route"] = route
            if route is None:
                return reply(f"I couldn’t find a continuous road route from {origin} to {dest}. Check the map for connections or choose a different starting point.", [card])
        except (httpx.HTTPError, KeyError, ValueError, IndexError):
            pass  # The map and provider links also work without an OSRM response.
    if show_distance:
        if route:
            return reply(f"{origin} to {dest} is about **{route['km']:g} km** by road.", [card])
        return reply(f"I couldn’t get the road distance from {origin} to {dest}. Use the directions link on the map to check.", [card])
    card["website"] = transport_site(mode, start, destination, day)
    title = {"bus": "Bus options", "cab": "Cab options", "drive": "Driving directions", "road": "Road travel"}[mode]
    message = f"{title} from {origin} to {dest}"
    if day:
        message += f" on {date.fromisoformat(day):%d %b %Y}"
    if travelers:
        message += f" for {travelers} traveler" + ("s" if travelers != 1 else "")
    if road.get("budget") and mode in {"bus", "cab"}:
        message += f". Your fare budget is {road['currency']} {road['budget']:,}. Compare the operator’s price before booking"
    choices = [x for x in ROAD_REPLIES if x.lower() != title.lower()]
    return reply(message + ".", [card], choices)
