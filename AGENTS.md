# Agents

This document describes the behavioral contracts for each agent in Schakel. All system prompts are defined as constants in `app/services/llm/router.py` (source of truth).

All agents operate in Spanish. All agent output that reaches TTS must be natural spoken language — no markdown, bullet lists, or code.

## Intent Router

**Prompt**: `ROUTER_SYSTEM_PROMPT`

Classifies user text into exactly one of three intents using structured JSON output with an enum constraint:

| Intent | Trigger | Example |
|--------|---------|---------|
| `DOMOTICA` | Device control (lights, switches, climate, covers, timers, scenes) | "enciende la luz del salon" |
| `MUSICA` | Music playback (play, pause, skip, volume) | "pon Despacito" |
| `GENERAL` | Everything else (questions, conversation, information) | "que tiempo hace manana" |

**Output**: `{"intent": "DOMOTICA" | "MUSICA" | "GENERAL"}`

**Fallback**: If classification fails (JSON parse error, unknown value), defaults to `GENERAL`.

---

## Domotica Agent

**Prompt**: `DOMOTICA_SYSTEM_PROMPT`

Translates natural language into a Home Assistant service call. Receives the current entity list as context so it only targets devices that actually exist.

**Output schema** (`DOMOTICA_JSON_SCHEMA`):

```json
{
  "domain": "light",
  "service": "turn_on",
  "target": {"entity_id": "light.salon"},
  "service_data": {},
  "confirmation": "Luz del salon encendida."
}
```

**Supported domains**: light, switch, climate, cover, fan, lock, timer, scene, script, input_boolean.

**Behavioral rules**:

- Output is exclusively JSON — never conversational text.
- The `confirmation` field is a single short spoken phrase (e.g. "Hecho.", "Temporizador puesto a 10 minutos.").
- If the user mentions a device not in the entity list, returns `domain: "unknown"` with confirmation "No he encontrado ese dispositivo."
- After parsing, the router executes `ha_client.call_service()` and returns the confirmation via TTS.
- If the HA service call fails, responds with "Ha habido un error al ejecutar la accion."

---

## Musica Agent

**Prompt**: `MUSICA_SYSTEM_PROMPT`

Translates natural language into a Spotify playback command. The router dispatches the parsed action to `SpotifyClient` and uses the real Spotify result (track/artist names from search) as the TTS response — not the LLM's guess.

**Output schema** (`MUSICA_JSON_SCHEMA`):

```json
{
  "action": "play_track",
  "query": "Despacito Luis Fonsi",
  "value": null,
  "confirmation": "Reproduciendo Despacito de Luis Fonsi."
}
```

**Available actions**:

| Action | query | value | Description |
|--------|-------|-------|-------------|
| `play_track` | search string | null | Search and play a track |
| `play_artist` | artist name | null | Play an artist's top tracks |
| `play_album` | album name | null | Play an album |
| `play_playlist` | playlist name | null | Play a playlist |
| `pause` | null | null | Pause playback |
| `resume` | null | null | Resume playback |
| `next` | null | null | Skip to next track |
| `previous` | null | null | Go to previous track |
| `volume` | null | 0-100 | Set volume percentage |

**Behavioral rules**:

- "Pon musica" without specifics maps to `resume`.
- If Spotify is not configured or has no cached token, returns "La musica no esta disponible todavia." without crashing.
- Confirmation text comes from the actual Spotify response, not the LLM output.

---

## General Agent

**Prompt**: `GENERAL_SYSTEM_PROMPT`

Conversational assistant for questions and general information. Can use either local (Ollama) or cloud (OpenAI-compatible) LLM backend, controlled by the `use_cloud` config flag.

**Behavioral rules**:

- Max 2-3 short sentences.
- Natural spoken language only — no markdown, lists, code, asterisks, numbering, or special formatting.
- Concise and direct.
- If the LLM call fails, responds with "Lo siento, no puedo responder ahora mismo."
