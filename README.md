# Schakel Voice

[![GitHub Release](https://img.shields.io/github/v/release/ragnarok22/schakel)](https://github.com/ragnarok22/schakel/releases)
[![CI](https://github.com/ragnarok22/schakel/actions/workflows/ci.yml/badge.svg)](https://github.com/ragnarok22/schakel/actions/workflows/ci.yml)
[![Docs](https://github.com/ragnarok22/schakel/actions/workflows/docs.yml/badge.svg)](https://github.com/ragnarok22/schakel/actions/workflows/docs.yml)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-integration-41BDF5?logo=homeassistant)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.13+](https://img.shields.io/badge/python-3.13+-blue.svg)](https://www.python.org/downloads/)

Orchestrator middleware for home automation and local voice assistance. Schakel sits between a voice satellite (M5Stack Atom Echo) and Home Assistant, routing spoken commands through STT, an intent classifier, and specialized agents before responding via TTS.

**[Documentation](https://ragnarok22.github.io/schakel/)** | **[Configuration Guide](https://ragnarok22.github.io/schakel/getting-started/configuration/)** | **[Agent Architecture](https://ragnarok22.github.io/schakel/architecture/agents/)**

## Architecture

```mermaid
flowchart TB
    subgraph Satellite["Voice Satellite"]
        mic[Microphone]
        speaker[Speaker]
    end

    subgraph Schakel["Schakel Middleware"]
        ws["WebSocket\n/ws/audio"]
        ww[Wake Word\nDetection]
        stt["STT\n(Whisper)"]
        router{{"Intent Router\n(Classifier LLM)"}}
        tts["TTS Engine"]

        ws --> ww --> stt --> router
        tts --> ws
    end

    subgraph Agents["Specialized Agents"]
        domotica["Domotica Agent\n(HA Translator)"]
        musica["Musica Agent\n(Spotify)"]
        general["General Agent\n(Conversational)"]
    end

    subgraph External["External Services"]
        ha["Home Assistant\nAPI"]
        spotify["Spotify\nAPI"]
        llm_local["Local LLM\n(Ollama)"]
        llm_cloud["Cloud LLM\n(OpenAI-compatible)"]
    end

    mic -- "audio bytes" --> ws
    ws -- "audio bytes" --> speaker

    router -- "DOMOTICA" --> domotica
    router -- "MUSICA" --> musica
    router -- "GENERAL" --> general

    domotica -- "JSON action" --> ha
    musica --> spotify
    general --> llm_local
    general --> llm_cloud

    domotica -- "confirmation" --> tts
    musica -- "response" --> tts
    general -- "response" --> tts
```

Audio flows through a two-state WebSocket pipeline:

1. **LISTENING** — streams audio through wake word detection (openwakeword). All audio is discarded until the wake word is heard.
2. **RECORDING** — buffers audio for 3 seconds, then runs the full pipeline: Whisper STT → intent classification → agent dispatch → Piper TTS → audio response back to the satellite.

The intent router classifies each utterance as **DOMOTICA** (device control), **MUSICA** (Spotify playback), or **GENERAL** (conversation), and dispatches to the corresponding agent. See [AGENTS.md](AGENTS.md) for the full behavioral contracts.

## Quick Start

```bash
# Install dependencies
uv sync

# Copy and edit the config
cp config.yaml.example config.yaml

# Start the dev server
make dev
```

### Prerequisites

- Python 3.13+ and [uv](https://docs.astral.sh/uv/)
- A running [Home Assistant](https://www.home-assistant.io/) instance with a long-lived access token
- [Ollama](https://ollama.com/) with a pulled model (`ollama pull llama3:8b`), or a cloud LLM API key
- (Optional) [Spotify Developer](https://developer.spotify.com/dashboard) credentials
- (Optional) M5Stack Atom Echo for the voice satellite

## Configuration

Schakel reads `config.yaml` at startup. Only `server` and `home_assistant` are required — everything else has sensible defaults.

```yaml
server:
  host: "0.0.0.0"
  port: 8000

home_assistant:
  url: "http://192.168.1.100:8123"
  token: "your_long_lived_access_token_here"

audio:
  wake_word: "alexa"              # openwakeword model name
  stt_model: "tiny"               # faster-whisper: tiny/small/medium/large
  stt_language: "es"
  tts_voice: "/path/to/es_ES-davefx-medium.onnx"

llm:
  ollama_url: "http://localhost:11434"
  router_model: "llama3:8b"
  general_model: "llama3:8b"
  domotica_model: "llama3:8b"
  musica_model: "llama3:8b"
  use_cloud: false                # set true + cloud_api_key to use a cloud provider
  # cloud_provider: "openai"      # "openai", "anthropic", or "mistral"
  # cloud_api_key: ""
  # cloud_model: ""               # empty = provider default

spotify:
  client_id: ""
  client_secret: ""
  redirect_uri: "http://localhost:8888/callback"
  token_cache_path: ".spotify_cache"
```

For a full walkthrough of all options including cloud LLM providers, see the [Configuration Guide](https://ragnarok22.github.io/schakel/getting-started/configuration/).

### Spotify setup (optional)

1. Create an app at [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard).
2. Add `http://localhost:8888/callback` as a redirect URI.
3. Fill in the `spotify` section of `config.yaml`.
4. Run the one-time OAuth flow:

```bash
uv run python -m app.services.music.spotify
```

If Spotify is not configured, the music agent gracefully returns a "not available" message.

## Endpoints

- `GET /` — health check
- `WS /ws/audio` — audio WebSocket (16-bit PCM, 16 kHz, mono)
- `GET /docs` — Swagger UI (auto-generated)
- `GET /redoc` — ReDoc (auto-generated)

## Voice Satellite

An ESPHome config for the M5Stack Atom Echo is included at `esphome/atom-echo.yaml`. It configures the I2S microphone, speaker, status LED, and button for 16 kHz, 16-bit mono audio. See the [hardware docs](https://ragnarok22.github.io/schakel/hardware/atom-echo/) for flashing instructions.

> **Note:** A custom ESPHome external component is needed to bridge the Atom Echo to Schakel's raw WebSocket protocol. The built-in `voice_assistant` component speaks HA's pipeline protocol, which is a different format.

## Docker

Pre-built images are published to GitHub Container Registry on every release:

```bash
docker pull ghcr.io/ragnarok22/schakel:latest
```

Or use Docker Compose to start Schakel and Ollama together:

```bash
make docker-up      # Start Schakel + Ollama containers
make docker-down    # Stop containers
make docker-logs    # Tail Schakel logs
```

See the [deployment docs](https://ragnarok22.github.io/schakel/deployment/docker/) for configuration, volume mounts, and local build instructions.

## Development

```bash
make format   # Auto-format and auto-fix lint issues
make lint     # Check formatting and lint without modifying files
make test     # Run tests
make check    # lint + test
make docs     # Serve documentation locally at http://127.0.0.1:8001
make help     # Show all available targets
```

Run a single test:

```bash
uv run pytest tests/test_router.py::test_classify_domotica -v
```

## License

MIT License. See [LICENSE](LICENSE) for details.
