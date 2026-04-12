# Getting Started

## Prerequisites

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) -- fast Python package manager
- A running [Home Assistant](https://www.home-assistant.io/) instance
- [Ollama](https://ollama.com/) running locally (or a cloud LLM API key)
- (Optional) [Spotify Developer](https://developer.spotify.com/dashboard) credentials for music control
- (Optional) [Docker](https://www.docker.com/) for containerized deployment
- (Optional) M5Stack Atom Echo for the voice satellite

## Quick Start

```bash
# Clone the repository
git clone https://github.com/ragnarok22/schakel.git
cd schakel

# Install dependencies
uv sync

# Copy the example config and edit it
cp config.yaml.example config.yaml

# Start the dev server
make dev
```

The service will be available at `http://localhost:8000` with:

- `GET /` -- health check
- `WS /ws/audio` -- audio WebSocket pipeline

## Next Steps

- [Installation](installation.md) -- detailed setup instructions for all components
- [Configuration](configuration.md) -- full config.yaml walkthrough with all options
- [M5Stack Atom Echo](../hardware/atom-echo.md) -- flash the voice satellite firmware
