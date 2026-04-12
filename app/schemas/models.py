from enum import Enum

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    service: str


class Intent(str, Enum):
    DOMOTICA = "DOMOTICA"
    MUSICA = "MUSICA"
    GENERAL = "GENERAL"


class HAAction(BaseModel):
    """A single Home Assistant service call matching the HA REST API format."""

    domain: str
    service: str
    target: dict = {}
    service_data: dict = {}


class MusicAction(BaseModel):
    """A parsed music command from the LLM."""

    action: str
    query: str | None = None
    value: int | None = None


class RouterResponse(BaseModel):
    """Unified response from the intent router."""

    intent: Intent
    text: str
    actions: list[HAAction] = []
    music_action: MusicAction | None = None
