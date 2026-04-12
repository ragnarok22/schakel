# Implementation Plan

## Phase 1: Foundation and Plumbing (done)

A running server with a bidirectional WebSocket, no AI involved yet.

- **Project structure** — Initialized the Python virtual environment, installed core dependencies (fastapi, uvicorn, websockets, pydantic), and created the folder layout (`app/core`, `app/api`, `app/services`, etc.).
- **Config validation** — Wrote Pydantic models in `schemas/models.py` and `core/config.py` to load and validate `config.yaml` at startup.
- **Parrot WebSocket** — Implemented the `/ws/audio` endpoint. At this stage the server receives audio chunks and echoes them back unchanged, validating that the bidirectional network connection works.
- **Dev tooling** — Makefile targets, ruff, pytest scaffolding, Docker skeleton.

## Phase 2: Ears and Mouth (done)

The server goes from a blind parrot to a machine that can transcribe speech and read text aloud.

- **Wake Word Detection** — Integrated openwakeword into the WebSocket flow in `services/audio/wakeword.py`. The server ignores audio until it hears the activation keyword (e.g. "Schakel").
- **STT (Whisper)** — Connected faster-whisper in `services/audio/stt.py`. When the wake word fires, audio accumulates and is sent to Whisper, which outputs the transcribed text.
- **TTS (Piper)** — Integrated piper-tts in `services/audio/tts.py`. Converts text into an audio stream returned over the WebSocket to the satellite speaker.

## Phase 3: Brain and Hands (done)

Add intelligence to the transcribed text and connect it to the home infrastructure.

- **Home Assistant Client** — Implemented `services/home_assistant/client.py`. Async HTTP client (httpx) using the long-lived access token to discover entities (`GET /api/states`) and call services (`POST /api/services/{domain}/{service}`) with HA's native `target`/`service_data` format. Filters to actionable domains for LLM context.
- **LLM Router** — Implemented `services/llm/router.py`. Two backends: `local.py` (Ollama) and `cloud.py` (OpenAI-compatible). The router classifies intent via structured JSON output, dispatches to DOMOTICA (HA action + brief confirmation) or GENERAL (conversational LLM). MUSICA is stubbed for Phase 5.
- **TTS** — Implemented `services/audio/tts.py`. Piper voice synthesis with automatic resampling from model native rate to 16 kHz for satellite compatibility.
- **Main Loop** — Wired the full pipeline: Whisper transcribes -> router classifies intent -> agent handles (HA action or LLM response) -> Piper synthesizes audio -> WebSocket sends bytes back to satellite.

## Phase 4: Deployment and Satellites (done)

Move the project out of the dev environment and onto real hardware.

- **Containerization** — Two-stage `Dockerfile` (uv builder + slim runtime with `libgomp1`) and `compose.yaml` with Schakel + Ollama services. Volume mounts for `config.yaml` (secrets), HuggingFace model cache (Whisper), and piper voice files. Docker-aware `config.yaml.example` template. Added `docker-build`, `docker-up`, `docker-down`, and `docker-logs` Makefile targets.
- **Hardware** — ESPHome config for the M5Stack Atom Echo (`esphome/atom-echo.yaml`): I2S microphone, I2S speaker, status LED, button, WiFi. Note: a custom ESPHome external component is needed to bridge the Atom Echo to Schakel's raw WebSocket protocol (the built-in `voice_assistant` speaks HA's pipeline protocol).

## Phase 5: The DJ (done)

Integrate music control via Spotify.

- **Spotify Client** — Implemented `services/music/spotify.py`. Thin async wrapper around `spotipy` for voice-controlled playback: search + play tracks/artists/albums/playlists, pause, resume, skip, volume. Uses OAuth2 Authorization Code flow with `CacheFileHandler` for automatic token refresh. All spotipy calls run in `asyncio.to_thread` to avoid blocking.
- **Music Agent** — Added `MUSICA_SYSTEM_PROMPT` and `_handle_musica()` to `router.py`. The LLM translates natural language to a structured music command JSON (`action`, `query`, `value`, `confirmation`), then the router dispatches to the matching `SpotifyClient` method. Confirmation text comes from actual Spotify search results, not the LLM guess.
- **Config** — Added `SpotifyConfig` (client_id, client_secret, redirect_uri, token_cache_path) with empty defaults so existing setups without Spotify config continue to work. Added `musica_model` to `LLMConfig`.
- **Graceful degradation** — When Spotify is not configured or no cached token exists, the MUSICA intent returns "La música no está disponible todavía." instead of crashing. One-time OAuth setup via `python -m app.services.music.spotify`.
