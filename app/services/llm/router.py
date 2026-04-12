import json
import logging

from app.schemas.models import HAAction, Intent, MusicAction, RouterResponse
from app.services.home_assistant.client import HomeAssistantClient
from app.services.llm.cloud import CloudLLM
from app.services.llm.local import LocalLLM
from app.services.music.spotify import SpotifyClient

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

MUSICA_SYSTEM_PROMPT = """\
Eres un traductor de lenguaje natural a comandos de música de Spotify. \
El usuario te dice qué quiere hacer y tú respondes EXCLUSIVAMENTE con un JSON \
que describe la acción.

Acciones disponibles:
- play_track: reproducir una canción específica (query = nombre de la canción y/o artista)
- play_artist: reproducir música de un artista (query = nombre del artista)
- play_album: reproducir un álbum (query = nombre del álbum y/o artista)
- play_playlist: reproducir una lista de reproducción (query = nombre de la lista)
- pause: pausar la reproducción
- resume: reanudar la reproducción
- next: siguiente canción
- previous: canción anterior
- volume: ajustar el volumen (value = número entre 0 y 100)

Responde SOLO con un JSON con esta estructura, sin texto adicional:
{{
  "action": "play_track",
  "query": "Despacito Luis Fonsi",
  "value": null,
  "confirmation": "Reproduciendo Despacito de Luis Fonsi."
}}

Para pause, resume, next, previous: query y value deben ser null.
Para volume: query debe ser null, value debe ser el porcentaje.
Para play_*: value debe ser null, query debe incluir la búsqueda.

Si el usuario dice "pon música" sin especificar qué, usa action "resume" con \
confirmation "Reanudando la música.".

El campo "confirmation" debe ser una frase breve en español confirmando la acción \
(máximo 1 frase, sin formato markdown).\
"""

MUSICA_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": [
                "play_track",
                "play_artist",
                "play_album",
                "play_playlist",
                "pause",
                "resume",
                "next",
                "previous",
                "volume",
            ],
        },
        "query": {"type": ["string", "null"]},
        "value": {"type": ["integer", "null"]},
        "confirmation": {"type": "string"},
    },
    "required": ["action", "query", "value", "confirmation"],
}


class IntentRouter:
    def __init__(
        self,
        local_llm: LocalLLM,
        cloud_llm: CloudLLM | None,
        ha_client: HomeAssistantClient,
        spotify_client: SpotifyClient | None = None,
        router_model: str = "llama3:8b",
        domotica_model: str = "llama3:8b",
        general_model: str = "llama3:8b",
        musica_model: str = "llama3:8b",
        use_cloud: bool = False,
    ) -> None:
        self._local = local_llm
        self._cloud = cloud_llm
        self._ha = ha_client
        self._spotify = spotify_client
        self._router_model = router_model
        self._domotica_model = domotica_model
        self._general_model = general_model
        self._musica_model = musica_model
        self._use_cloud = use_cloud and cloud_llm is not None

    async def route(self, text: str) -> RouterResponse:
        """Classify intent and dispatch to the appropriate agent."""
        intent = await self._classify(text)

        if intent == Intent.DOMOTICA:
            return await self._handle_domotica(text)
        elif intent == Intent.MUSICA:
            return await self._handle_musica(text)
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

    async def _handle_musica(self, text: str) -> RouterResponse:
        """Translate natural language to a music command, execute it, return confirmation."""
        if self._spotify is None or not self._spotify.available:
            return RouterResponse(
                intent=Intent.MUSICA,
                text="La música no está disponible todavía.",
            )

        try:
            raw = await self._local.chat_json(
                system_prompt=MUSICA_SYSTEM_PROMPT,
                user_message=text,
                model=self._musica_model,
                json_schema=MUSICA_JSON_SCHEMA,
            )
            parsed = json.loads(raw)
            confirmation = parsed.pop("confirmation", "Hecho.")
            music_action = MusicAction(
                action=parsed["action"],
                query=parsed.get("query"),
                value=parsed.get("value"),
            )
        except (json.JSONDecodeError, KeyError, ValueError) as exc:
            logger.error("MUSICA action parsing failed: %s", exc)
            return RouterResponse(
                intent=Intent.MUSICA,
                text="Lo siento, no he entendido qué música quieres.",
            )

        try:
            match music_action.action:
                case "play_track":
                    result_text = await self._spotify.play_track(
                        music_action.query or ""
                    )
                case "play_artist":
                    result_text = await self._spotify.play_artist(
                        music_action.query or ""
                    )
                case "play_album":
                    result_text = await self._spotify.play_album(
                        music_action.query or ""
                    )
                case "play_playlist":
                    result_text = await self._spotify.play_playlist(
                        music_action.query or ""
                    )
                case "pause":
                    result_text = await self._spotify.pause()
                case "resume":
                    result_text = await self._spotify.resume()
                case "next":
                    result_text = await self._spotify.next_track()
                case "previous":
                    result_text = await self._spotify.previous_track()
                case "volume":
                    result_text = await self._spotify.set_volume(
                        music_action.value or 50
                    )
                case _:
                    result_text = confirmation
        except Exception as exc:
            logger.error("Spotify command failed: %s", exc)
            return RouterResponse(
                intent=Intent.MUSICA,
                text="Ha habido un error al controlar la música.",
                music_action=music_action,
            )

        return RouterResponse(
            intent=Intent.MUSICA,
            text=result_text or confirmation,
            music_action=music_action,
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
