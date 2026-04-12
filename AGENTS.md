# Agents

This document describes the behavioral contracts for each agent in Schakel. All system prompts are defined as constants in `app/services/llm/router.py` (source of truth). JSON schemas that constrain LLM output are defined alongside the prompts.

All agents operate in Spanish. All agent output that reaches TTS must be natural spoken language — no markdown, bullet lists, or code.

## Intent Router

**Prompt**: `ROUTER_SYSTEM_PROMPT`

Classifies user text into exactly one of three intents using structured JSON output with an enum constraint:

| Intent | Trigger | Example |
|--------|---------|---------|
| `DOMOTICA` | Device control (lights, switches, climate, covers, timers, scenes) | "enciende la luz del salon" |
| `MUSICA` | Music playback (play, pause, skip, volume) | "pon Despacito" |
| `GENERAL` | Everything else (questions, conversation, information) | "que tiempo hace manana" |

**Output schema** (`INTENT_JSON_SCHEMA`):

```json
{
  "type": "object",
  "properties": {
    "intent": {"type": "string", "enum": ["DOMOTICA", "MUSICA", "GENERAL"]}
  },
  "required": ["intent"]
}
```

**Fallback**: If classification fails (JSON parse error, unknown value), defaults to `GENERAL`.

**Backend**: Always uses the local Ollama backend with `router_model` for fast classification.

---

## Domotica Agent

**Prompt**: `DOMOTICA_SYSTEM_PROMPT`

Translates natural language into a Home Assistant service call. Receives the current entity list as context (injected via `{entities}` placeholder) so it only targets devices that actually exist.

**Output schema** (`DOMOTICA_JSON_SCHEMA`):

```json
{
  "type": "object",
  "properties": {
    "domain": {"type": "string"},
    "service": {"type": "string"},
    "target": {"type": "object"},
    "service_data": {"type": "object"},
    "confirmation": {"type": "string"}
  },
  "required": ["domain", "service", "target", "service_data", "confirmation"]
}
```

**Example output**:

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

**Supported services per domain**:

| Domain | Services | service_data |
|--------|----------|--------------|
| `light` | `turn_on`, `turn_off`, `toggle` | `brightness` (0-255), `color_name` |
| `switch` | `turn_on`, `turn_off`, `toggle` | — |
| `climate` | `set_temperature`, `turn_on`, `turn_off` | `temperature` |
| `cover` | `open_cover`, `close_cover`, `stop_cover` | — |
| `fan` | `turn_on`, `turn_off`, `toggle` | — |
| `lock` | `lock`, `unlock` | — |
| `timer` | `start`, `cancel`, `pause` | `duration` (e.g. `"00:10:00"`) |
| `scene` | `turn_on` | — |
| `script` | `turn_on` | — |
| `input_boolean` | `turn_on`, `turn_off`, `toggle` | — |

**Behavioral rules**:

- Output is exclusively JSON — never conversational text.
- The `confirmation` field is a single short spoken phrase (e.g. "Hecho.", "Temporizador puesto a 10 minutos.").
- If the user mentions a device not in the entity list, returns `domain: "unknown"` with confirmation "No he encontrado ese dispositivo."

**Execution flow** (in `IntentRouter._handle_domotica`):

1. Fetch current entity list from HA via `ha_client.get_entities_summary()`.
2. Send user text + entity list to the domotica LLM.
3. Parse JSON response into an `HAAction` + `confirmation`.
4. If `domain == "unknown"`, return the confirmation without calling HA.
5. Call `ha_client.call_service(domain, service, target, service_data)`.
6. On success, return the `confirmation` to TTS.
7. On HA call failure, return "Ha habido un error al ejecutar la accion."
8. On JSON parse failure, return "Lo siento, no he entendido que dispositivo quieres controlar."

**Backend**: Always uses the local Ollama backend with `domotica_model`.

---

## Musica Agent

**Prompt**: `MUSICA_SYSTEM_PROMPT`

Translates natural language into a Spotify playback command. The router dispatches the parsed action to `SpotifyClient` and uses the real Spotify result (track/artist names from search) as the TTS response — not the LLM's guess.

**Output schema** (`MUSICA_JSON_SCHEMA`):

```json
{
  "type": "object",
  "properties": {
    "action": {
      "type": "string",
      "enum": ["play_track", "play_artist", "play_album", "play_playlist",
               "pause", "resume", "next", "previous", "volume"]
    },
    "query": {"type": ["string", "null"]},
    "value": {"type": ["integer", "null"]},
    "confirmation": {"type": "string"}
  },
  "required": ["action", "query", "value", "confirmation"]
}
```

**Example output**:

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
- Confirmation text comes from the actual Spotify response, not the LLM output (the LLM's `confirmation` is only used as a fallback).

**Execution flow** (in `IntentRouter._handle_musica`):

1. If Spotify is not configured or has no cached token, return "La musica no esta disponible todavia." without calling the LLM.
2. Send user text to the musica LLM.
3. Parse JSON response into a `MusicAction` + `confirmation`.
4. Dispatch to the corresponding `SpotifyClient` method (e.g. `play_track(query)`).
5. The Spotify client returns a result string with real track/artist names.
6. Return the Spotify result to TTS (overrides the LLM's `confirmation`). Fall back to the LLM's `confirmation` if the Spotify result is empty.
7. On Spotify call failure, return "Ha habido un error al controlar la musica."
8. On JSON parse failure, return "Lo siento, no he entendido que musica quieres."

**Backend**: Always uses the local Ollama backend with `musica_model`.

---

## General Agent

**Prompt**: `GENERAL_SYSTEM_PROMPT`

Conversational assistant for questions and general information. This is the catch-all agent — any intent that isn't `DOMOTICA` or `MUSICA` lands here.

**Output**: Free-form text (no JSON schema). The LLM response is sent directly to TTS.

**Behavioral rules**:

- Max 2-3 short sentences.
- Natural spoken language only — no markdown, lists, code, asterisks, numbering, or special formatting.
- Concise and direct.

**Execution flow** (in `IntentRouter._handle_general`):

1. If `use_cloud` is true and a cloud LLM is configured, send to the cloud backend.
2. Otherwise, send to the local Ollama backend with `general_model`.
3. Return the LLM response text to TTS.
4. On LLM call failure, return "Lo siento, no puedo responder ahora mismo."

**Backend**: Uses local Ollama (default) or cloud LLM (OpenAI, Anthropic, Mistral) depending on `use_cloud` config flag. This is the only agent that supports the cloud backend.
