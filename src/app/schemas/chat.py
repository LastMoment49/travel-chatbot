from pydantic import BaseModel, Field
from typing import Literal, Optional, List

class ChatRequest(BaseModel):
    message: str
    session_id: str
    request_id: Optional[str] = Field(default=None, max_length=128)

class BookingWebsite(BaseModel):
    name: str
    url: str
    reason: str


class MapPlace(BaseModel):
    name: str
    label: str
    country: str = ""
    point: tuple[float, float] | None = None


class DrivingRoute(BaseModel):
    line: list[tuple[float, float]]
    km: float
    minutes: int


class TripMap(BaseModel):
    origin: MapPlace | None = None
    destination: MapPlace
    mode: Literal["map", "drive", "road", "cab", "bus"]
    route: DrivingRoute | None = None


class TripSuggestion(BaseModel):
    destination: str
    detail: str = ""
    website: BookingWebsite | None = None
    map: TripMap | None = None


class ChatResponse(BaseModel):
    message: str
    options: List[dict] = Field(default_factory=list)
    clarification_needed: bool = False
    quick_replies: List[str] = Field(default_factory=list)
    ticket: Optional[dict] = None
    followup_message: Optional[str] = None
    followup_quick_replies: List[str] = Field(default_factory=list)
    current_flow: Optional[str] = None
    suggestions: list[TripSuggestion] = Field(default_factory=list)
