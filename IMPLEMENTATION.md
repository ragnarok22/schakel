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

## Phase 3: Brain and Hands (pending)

Add intelligence to the transcribed text and connect it to the home infrastructure.

- **Home Assistant Client** — Implement `services/home_assistant/client.py`. Using the long-lived access token from config, create an adapter that calls the HA REST/WebSocket API to discover entities and execute services on Zigbee/Wi-Fi devices.
- **LLM Router** — Implement `services/llm/router.py`. Connect to the language model (OpenAI API or a local model via Ollama). Feed the Whisper transcript to the LLM with the system prompts defined in `AGENTS.md` to classify the intent (`DOMOTICA`, `MUSICA`, `GENERAL`) and dispatch to the appropriate agent.
- **Main Loop** — Wire everything together: Whisper transcribes -> LLM classifies as home automation -> HA client turns off the plug -> LLM generates confirmation "Plug turned off" -> Piper synthesizes audio -> WebSocket sends it back.

## Phase 4: Deployment and Satellites (pending)

Move the project out of the dev environment and onto real hardware.

- **Containerization** — Write the `Dockerfile` and `compose.yaml` to package the FastAPI app with the system dependencies required for audio processing. Deploy the container on the Ubuntu server.
- **Hardware** — Flash the M5Stack Atom Echo using ESPHome. Configure its firmware to point directly at the Schakel container's IP and port.

## Phase 5: The DJ (pending)

Once the home automation system is robust and private, integrate music control.

- **Music Agent** — Implement `services/music/spotify.py`. Update `router.py` so that when the LLM detects a "play music" intent, it sends a command to the Spotify API (or to Home Assistant if using a music add-on) instead of producing a spoken response.
