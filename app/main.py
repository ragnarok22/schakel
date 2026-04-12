from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.core.config import load_config


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
    config = load_config()
    application.state.config = config
    print(f"Schakel Voice starting on {config.server.host}:{config.server.port}")
    print(f"Home Assistant URL: {config.home_assistant.url}")
    yield


app = FastAPI(
    title="Schakel Voice",
    description="Orchestrator middleware for home automation and local voice assistance.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/")
async def health_check():
    return {"status": "online", "service": "Schakel Voice"}


@app.websocket("/ws/audio")
async def audio_parrot(websocket: WebSocket):
    """Parrot mode: receives audio bytes and echoes them back unchanged."""
    await websocket.accept()
    print("Voice satellite connected.")

    try:
        while True:
            audio_chunk = await websocket.receive_bytes()
            await websocket.send_bytes(audio_chunk)
    except WebSocketDisconnect:
        print("Voice satellite disconnected.")
    except Exception as exc:
        print(f"Error in audio stream: {exc}")


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
