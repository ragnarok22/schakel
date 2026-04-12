# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Development Commands

```bash
make dev        # Start uvicorn dev server with auto-reload
make format     # Auto-format (ruff format) + auto-fix lint (ruff check --fix)
make lint       # Check formatting and lint without modifying files
make test       # Run pytest with verbose output
make check      # lint + test in sequence
```

Run a single test:
```bash
uv run pytest tests/test_placeholder.py::test_placeholder -v
```

Dependencies are managed with `uv`. Install with `uv sync`.

## Architecture

Schakel is a FastAPI middleware that sits between a voice satellite (microphone/speaker hardware) and external services (Home Assistant, Spotify, LLMs). Audio flows through a WebSocket pipeline:

**Voice Satellite** -> WebSocket (`/ws/audio`) -> Wake Word Detection -> STT (Whisper) -> Intent Router -> Agent -> TTS -> WebSocket -> **Voice Satellite**

### Intent routing and agents

The intent router (`app/services/llm/router.py`) classifies transcribed text into one of three intents using a fast LLM, then delegates to the matching agent:

- **DOMOTICA** — translates natural language into Home Assistant JSON actions (`app/services/home_assistant/client.py`). Outputs only a brief TTS confirmation (e.g. "Hecho"), never conversational text.
- **MUSICA** — controls playback via Spotify (`app/services/music/spotify.py`).
- **GENERAL** — answers general questions via LLM (`app/services/llm/local.py` for Llama, `app/services/llm/cloud.py` for cloud APIs). Responses must be natural speech (no markdown, no lists, under 3 sentences) since they are read aloud by TTS.

Agent system prompts and behavioral contracts are defined in `AGENTS.md`.

### LLM layer

Two LLM backends exist under `app/services/llm/`: `local.py` (e.g. Llama-3-8B) for fast on-device inference and `cloud.py` for cloud-hosted models. The router itself uses a small/fast model for intent classification.

### Configuration

`app/core/config.py` loads `config.yaml` at startup into Pydantic models (`AppConfig` -> `ServerConfig` + `HomeAssistantConfig`). The validated config is stored on `app.state.config` during the FastAPI lifespan.

## Agent System Prompts

System prompts for all agents are defined as constants in `app/services/llm/router.py` (source of truth):

- **ROUTER_SYSTEM_PROMPT** — Intent classifier. Given user text, outputs `{"intent": "DOMOTICA"|"MUSICA"|"GENERAL"}`. Spanish language. Uses structured JSON output with enum constraint.
- **DOMOTICA_SYSTEM_PROMPT** — Receives the current HA entity list as context. Translates natural language into an HA action JSON (`{domain, service, target, service_data, confirmation}`). The `confirmation` field is a brief spoken phrase (e.g. "Hecho.", "Temporizador puesto a 10 minutos."). Never generates conversational text.
- **GENERAL_SYSTEM_PROMPT** — Conversational assistant. Spanish. Max 2-3 sentences. No markdown, lists, or code. Natural spoken language only.

## Code Style

- Python 3.13+, formatted and linted with `ruff`
- Pydantic for all config and data validation
- All agent responses that reach TTS must be natural spoken language — no markdown, bullet lists, or code
