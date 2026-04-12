# Schakel Voice

Orchestrator middleware for home automation and local voice assistance. Schakel sits between a voice satellite and Home Assistant, routing spoken commands through STT, an intent classifier, and specialized agents (home automation, music, general conversation) before responding via TTS.

## Architecture

```
Satellite (mic) ──WebSocket──▶ Schakel ──▶ STT (Whisper)
                                 │
                            Intent Router
                           ╱      │      ╲
                     Domótica   Música   General
                        │         │         │
                  Home Assistant  Spotify   LLM
                        ╲         │        ╱
                         ◀── TTS ◀─┘──────╯
                              │
              Satellite (speaker) ◀─────────╯
```

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/)
- A running Home Assistant instance

## Setup

```bash
# Install dependencies
uv sync

# Copy and edit the config
cp config.yaml config.local.yaml
# Edit config.local.yaml with your HA URL and token
```

## Usage

```bash
# Start the dev server
make dev

# Or directly
uv run uvicorn app.main:app --reload
```

The service exposes:

- `GET /` — health check
- `WS /ws/audio` — audio WebSocket (currently in parrot mode)

## Development

```bash
make format   # Auto-format and auto-fix lint issues
make lint     # Check formatting and lint without modifying files
make test     # Run tests
make check    # lint + test
make help     # Show available targets
```

## Configuration

Schakel reads `config.yaml` at startup:

```yaml
server:
  host: "0.0.0.0"
  port: 8000

home_assistant:
  url: "http://192.168.1.100:8123"
  token: "your_long_lived_access_token_here"
```

## License

Private — all rights reserved.
