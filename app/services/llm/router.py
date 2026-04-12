import json
import logging

from app.schemas.models import HAAction, Intent, RouterResponse
from app.services.home_assistant.client import HomeAssistantClient
from app.services.llm.cloud import CloudLLM
from app.services.llm.local import LocalLLM

logger = logging.getLogger(__name__)

# ── System prompts ────────────────────────────────────────────────────

ROUTER_SYSTEM_PROMPT = """\
Eres un clasificador de intenciones para un asistente de voz doméstico. \
Clasifica el mensaje del usuario en exactamente una de estas categorías:

- DOMOTICA: el usuario quiere controlar dispositivos del hogar (luces, enchufes, \
termostato, persianas, ventiladores, cerraduras, temporizadores, escenas). \
Ejemplos: "enciende la luz del salón", "apaga el enchufe", "pon un temporizador \
de 10 minutos", "sube la persiana", "pon el termostato a 22 grados".
- MUSICA: el usuario quiere reproducir, pausar o controlar música. \
Ejemplos: "pon música", "siguiente canción", "para la música".
- GENERAL: cualquier otra cosa — preguntas, conversación, peticiones de información. \
Ejemplos: "qué tiempo hace mañana", "cuéntame un chiste", "quién fue Napoleón".

Responde SOLO con un JSON: {"intent": "DOMOTICA"} o {"intent": "MUSICA"} \
o {"intent": "GENERAL"}. Sin explicaciones.\
"""

DOMOTICA_SYSTEM_PROMPT = """\
Eres un traductor de lenguaje natural a acciones de Home Assistant. \
El usuario te dice qué quiere hacer y tú respondes EXCLUSIVAMENTE con un JSON \
que describe la acción.

Entidades disponibles en el hogar:
{entities}

Responde SOLO con un JSON con esta estructura, sin texto adicional:
{{
  "domain": "light",
  "service": "turn_on",
  "target": {{"entity_id": "light.salon"}},
  "service_data": {{}},
  "confirmation": "Luz del salón encendida."
}}

Servicios comunes:
- light: turn_on, turn_off, toggle (service_data opcional: brightness 0-255, color_name)
- switch: turn_on, turn_off, toggle
- climate: set_temperature (service_data: {{"temperature": 22}}), turn_on, turn_off
- cover: open_cover, close_cover, stop_cover
- fan: turn_on, turn_off, toggle
- lock: lock, unlock
- timer: start (service_data: {{"duration": "00:10:00"}}), cancel, pause
- scene: turn_on
- script: turn_on
- input_boolean: turn_on, turn_off, toggle

El campo "confirmation" debe ser una frase breve en español confirmando la acción \
(máximo 1 frase, sin formato markdown). Ejemplos: "Hecho.", "Temporizador puesto \
a 10 minutos.", "Luz del salón apagada."

Si el usuario menciona un dispositivo que no está en la lista, responde:
{{"domain": "unknown", "service": "unknown", "target": {{}}, "service_data": {{}}, \
"confirmation": "No he encontrado ese dispositivo."}}\
"""

GENERAL_SYSTEM_PROMPT = """\
Eres un asistente de voz amigable que responde en español. Tus respuestas serán \
leídas en voz alta por un sintetizador de voz, así que:
- Responde en máximo 2-3 frases cortas.
- Usa lenguaje natural hablado, nunca markdown, listas ni código.
- No uses asteriscos, guiones, numeración ni formato especial.
- Sé conciso y directo.\
"""

INTENT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["DOMOTICA", "MUSICA", "GENERAL"]},
    },
    "required": ["intent"],
}

DOMOTICA_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "domain": {"type": "string"},
        "service": {"type": "string"},
        "target": {"type": "object"},
        "service_data": {"type": "object"},
        "confirmation": {"type": "string"},
    },
    "required": ["domain", "service", "target", "service_data", "confirmation"],
}


class IntentRouter:
    def __init__(
        self,
        local_llm: LocalLLM,
        cloud_llm: CloudLLM | None,
        ha_client: HomeAssistantClient,
        router_model: str = "llama3:8b",
        domotica_model: str = "llama3:8b",
        general_model: str = "llama3:8b",
        use_cloud: bool = False,
    ) -> None:
        self._local = local_llm
        self._cloud = cloud_llm
        self._ha = ha_client
        self._router_model = router_model
        self._domotica_model = domotica_model
        self._general_model = general_model
        self._use_cloud = use_cloud and cloud_llm is not None

    async def route(self, text: str) -> RouterResponse:
        """Classify intent and dispatch to the appropriate agent."""
        intent = await self._classify(text)

        if intent == Intent.DOMOTICA:
            return await self._handle_domotica(text)
        elif intent == Intent.MUSICA:
            return RouterResponse(
                intent=Intent.MUSICA,
                text="La música no está disponible todavía.",
            )
        else:
            return await self._handle_general(text)

    async def _classify(self, text: str) -> Intent:
        """Use a fast LLM call to classify the user's intent."""
        try:
            raw = await self._local.chat_json(
                system_prompt=ROUTER_SYSTEM_PROMPT,
                user_message=text,
                model=self._router_model,
                json_schema=INTENT_JSON_SCHEMA,
            )
            parsed = json.loads(raw)
            return Intent(parsed["intent"])
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.warning(
                "Intent classification failed (%s), defaulting to GENERAL", exc
            )
            return Intent.GENERAL

    async def _handle_domotica(self, text: str) -> RouterResponse:
        """Translate natural language to HA action, execute it, return confirmation."""
        entities_summary = await self._ha.get_entities_summary()

        try:
            raw = await self._local.chat_json(
                system_prompt=DOMOTICA_SYSTEM_PROMPT.format(entities=entities_summary),
                user_message=text,
                model=self._domotica_model,
                json_schema=DOMOTICA_JSON_SCHEMA,
            )
            parsed = json.loads(raw)
            confirmation = parsed.pop("confirmation", "Hecho.")
            action = HAAction(**parsed)
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.error("DOMOTICA action parsing failed: %s", exc)
            return RouterResponse(
                intent=Intent.DOMOTICA,
                text="Lo siento, no he entendido qué dispositivo quieres controlar.",
            )

        if action.domain == "unknown":
            return RouterResponse(
                intent=Intent.DOMOTICA,
                text=confirmation,
            )

        try:
            await self._ha.call_service(
                domain=action.domain,
                service=action.service,
                target=action.target or None,
                service_data=action.service_data or None,
            )
        except Exception as exc:
            logger.error("HA service call failed: %s", exc)
            return RouterResponse(
                intent=Intent.DOMOTICA,
                text="Ha habido un error al ejecutar la acción.",
                actions=[action],
            )

        return RouterResponse(
            intent=Intent.DOMOTICA,
            text=confirmation,
            actions=[action],
        )

    async def _handle_general(self, text: str) -> RouterResponse:
        """Answer a general question using the LLM."""
        try:
            if self._use_cloud:
                response_text = await self._cloud.chat(
                    system_prompt=GENERAL_SYSTEM_PROMPT,
                    user_message=text,
                )
            else:
                response_text = await self._local.chat(
                    system_prompt=GENERAL_SYSTEM_PROMPT,
                    user_message=text,
                    model=self._general_model,
                )
        except Exception as exc:
            logger.error("General LLM call failed: %s", exc)
            return RouterResponse(
                intent=Intent.GENERAL,
                text="Lo siento, no puedo responder ahora mismo.",
            )

        return RouterResponse(intent=Intent.GENERAL, text=response_text)
