import json
import unicodedata
from pathlib import Path


def normalized(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name.casefold())
                   if not unicodedata.combining(c)).strip()


catalog_path = Path(__file__).resolve().parents[3] / "shared" / "destinations.json"
DESTINATIONS = json.loads(catalog_path.read_text(encoding="utf-8"))
BY_NAME = {normalized(name): place for place in DESTINATIONS
           for name in [place["name"], *place.get("aliases", [])]}


def catalog_destination(name):
    return BY_NAME.get(normalized(name))
