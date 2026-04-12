# Schakel Voice

Orchestrator middleware for home automation and local voice assistance. Schakel sits between a voice satellite and Home Assistant, routing spoken commands through STT, an intent classifier, and specialized agents (home automation, music, general conversation) before responding via TTS.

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
2. **RECORDING** — buffers audio until the recording limit is reached, then runs the full pipeline: Whisper STT -> intent classification -> agent dispatch -> Piper TTS -> audio response back to the satellite.

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- A running Home Assistant instance
- [Ollama](https://ollama.com/) running locally (or a cloud LLM API key)
- (Optional) Spotify Developer credentials for music control
- (Optional) Docker for containerized deployment

## Setup

```bash
# Install dependencies
uv sync

# Copy and edit the config
cp config.yaml.example config.yaml
```

Edit `config.yaml` with your Home Assistant URL/token and adjust audio, LLM, and Spotify settings as needed (see [Configuration](#configuration) below).

### Spotify setup (optional)

1. Create an app at [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) and note the client ID and secret.
2. Add `http://localhost:8888/callback` as a redirect URI in the Spotify app settings.
3. Fill in the `spotify` section of `config.yaml`.
4. Run the one-time OAuth flow to cache your token:

```bash
uv run python -m app.services.music.spotify
```

If Spotify is not configured, the MUSICA intent gracefully returns "La musica no esta disponible todavia." instead of crashing.

## Usage

```bash
# Start the dev server
make dev

# Or directly
uv run uvicorn app.main:app --reload
```

The service exposes:

- `GET /` — health check
- `WS /ws/audio` — audio WebSocket (16-bit PCM, 16 kHz, mono)

### Docker

```bash
make docker-build   # Build the image
make docker-up      # Start Schakel + Ollama containers
make docker-down    # Stop containers
make docker-logs    # Tail Schakel logs
```

The `compose.yaml` includes Schakel and Ollama as services, with volume mounts for `config.yaml`, HuggingFace model cache (Whisper), and Piper voice files.

### Voice satellite

An ESPHome config for the M5Stack Atom Echo is included at `esphome/atom-echo.yaml`. It configures the I2S microphone, speaker, status LED, and button. Note: a custom ESPHome external component is needed to bridge the Atom Echo to Schakel's raw WebSocket protocol (the built-in `voice_assistant` component speaks HA's pipeline protocol).

## Development

```bash
make format   # Auto-format and auto-fix lint issues
make lint     # Check formatting and lint without modifying files
make test     # Run tests (56 test cases)
make check    # lint + test
make help     # Show available targets
```

Run a single test:

```bash
uv run pytest tests/test_router.py::test_classify_domotica -v
```

## Configuration

Schakel reads `config.yaml` at startup. All sections except `server` and `home_assistant` are optional and have sensible defaults.

```yaml
server:
  host: "0.0.0.0"
  port: 8000

home_assistant:
  url: "http://192.168.1.100:8123"
  token: "your_long_lived_access_token_here"

audio:
  wake_word: "alexa"              # openwakeword model name
  stt_model: "tiny"               # faster-whisper model (tiny/small/medium/large)
  stt_language: "es"
  tts_voice: "/path/to/es_ES-davefx-medium.onnx"  # Piper ONNX voice

llm:
  ollama_url: "http://localhost:11434"
  router_model: "llama3:8b"       # Fast model for intent classification
  general_model: "llama3:8b"
  domotica_model: "llama3:8b"
  musica_model: "llama3:8b"
  use_cloud: false
  # cloud_api_key: ""
  # cloud_base_url: "https://api.openai.com/v1"
  # cloud_model: "gpt-5.4-mini"

spotify:
  client_id: ""
  client_secret: ""
  redirect_uri: "http://localhost:8888/callback"
  token_cache_path: ".spotify_cache"
```

## License

MIT License. See [LICENSE](LICENSE) for details.
