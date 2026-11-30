import re
import unicodedata
from functools import lru_cache

import airportsdata


CITY_AIRPORTS = {
    "seattle": "SEA",
    "rome": "FCO",
    "tokyo": "NRT",
    "singapore": "SIN",
    "pune": "PNQ",
    "mumbai": "BOM",
    "bombay": "BOM",
    "delhi": "DEL",
    "new delhi": "DEL",
    "bangalore": "BLR",
    "bengaluru": "BLR",
    "hyderabad": "HYD",
    "chennai": "MAA",
    "madras": "MAA",
    "kolkata": "CCU",
    "calcutta": "CCU",
    "goa": "GOI",
    "jaipur": "JAI",
    "dubai": "DXB",
    "bangkok": "BKK",
    "paris": "CDG",
    "london": "LHR",
    "new york": "JFK",
    "los angeles": "LAX",
    "san francisco": "SFO",
    "chicago": "ORD",
    "kuala lumpur": "KUL",
    "sydney": "SYD",
    "melbourne": "MEL",
    "jakarta": "CGK",
    "bali": "DPS",
    "denpasar": "DPS",
    "ho chi minh": "SGN",
    "hanoi": "HAN",
    "male": "MLE",
    "colombo": "CMB",
    "toronto": "YYZ",
    "vancouver": "YVR",
    "banglore": "BLR",
    "mangalore": "IXE",
    "mangaluru": "IXE",
    "manglore": "IXE",
    "ahmedabad": "AMD",
    "kochi": "COK",
    "cochin": "COK",
}

# Match multiword names once and keep the order in which the traveler said them.
_names = {**CITY_AIRPORTS, **{code.lower(): code for code in CITY_AIRPORTS.values()}}
_airports = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(_names, key=len, reverse=True))) + r")\b", re.I)


def find_airports(text: str):
    """Return each recognized airport and the words preceding it in this message."""
    previous_end = 0
    for match in _airports.finditer(text):
        yield _names[match.group().lower()], text[previous_end:match.start()].strip().lower()
        previous_end = match.end()

def _normalize(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)).strip()


@lru_cache(maxsize=1)
def _directory():
    records = airportsdata.load("IATA")
    cities = {}
    for code, airport in records.items():
        for value in (airport["city"], airport["name"]):
            cities.setdefault(_normalize(value), set()).add(code)
    return records, cities


def resolve_place(place: str, user_text: str) -> str | None:
    """Resolve a named place, or accept a literal airport code supplied by the traveler."""
    name = _normalize(place)
    if name in CITY_AIRPORTS:
        return CITY_AIRPORTS[name]
    records, cities = _directory()
    codes = cities.get(name, set())
    if len(codes) == 1:
        return next(iter(codes))
    code = name.upper()
    if code in records:
        if code in {found for found, _ in find_airports(user_text)} or re.search(rf"\b{re.escape(code)}\b", user_text, re.I):
            return code
        # A model-generated code must agree with a city in the user's message.
        city = _normalize(records[code]["city"])
        if city and re.search(rf"\b{re.escape(city)}\b", _normalize(user_text)) and len(cities.get(city, ())) == 1:
            return code
    return None
