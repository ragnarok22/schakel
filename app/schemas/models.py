from enum import Enum

from pydantic import BaseModel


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


class RouterResponse(BaseModel):
    """Unified response from the intent router."""

    intent: Intent
    text: str
    actions: list[HAAction] = []
