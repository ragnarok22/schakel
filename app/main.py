import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from enum import Enum

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.core.config import load_config
from app.services.audio.stt import SpeechToText
from app.services.audio.wakeword import WakeWordDetector

# 3 seconds of 16 kHz, 16-bit mono PCM
RECORDING_LIMIT = 16000 * 2 * 3


class VoiceState(str, Enum):
    LISTENING = "listening"
    RECORDING = "recording"


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
    config = load_config()
    application.state.config = config

    print("Loading AI models...")
    application.state.ww_detector = WakeWordDetector(
        wake_word_name=config.audio.wake_word,
    )
    application.state.stt_engine = SpeechToText(
        model_size=config.audio.stt_model,
        language=config.audio.stt_language,
    )
    print(
        f"Schakel Voice ready on {config.server.host}:{config.server.port} "
        f"| wake_word={config.audio.wake_word} stt_model={config.audio.stt_model}"
    )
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
async def audio_pipeline(websocket: WebSocket):
    """Voice pipeline: wake word detection -> recording -> STT."""
    await websocket.accept()
    print("Voice satellite connected.")

    ww_detector: WakeWordDetector = websocket.app.state.ww_detector
    stt_engine: SpeechToText = websocket.app.state.stt_engine

    state = VoiceState.LISTENING
    audio_buffer = bytearray()

    try:
        while True:
            audio_chunk = await websocket.receive_bytes()

            if state == VoiceState.LISTENING:
                if ww_detector.process_chunk(audio_chunk):
                    print(
                        f"Wake word '{websocket.app.state.config.audio.wake_word}' detected!"
                    )
                    state = VoiceState.RECORDING
                    audio_buffer = bytearray()

            elif state == VoiceState.RECORDING:
                audio_buffer.extend(audio_chunk)

                if len(audio_buffer) >= RECORDING_LIMIT:
                    try:
                        text = await asyncio.to_thread(
                            stt_engine.transcribe, bytes(audio_buffer)
                        )
                        print(f"Transcription: {text}")
                        # TODO: Phase 3 -> send text to LLM/HA router
                    except Exception as exc:
                        print(f"Transcription error: {exc}")
                    finally:
                        audio_buffer = bytearray()
                        state = VoiceState.LISTENING

    except WebSocketDisconnect:
        print("Voice satellite disconnected.")
    except Exception as exc:
        print(f"Error in audio stream: {exc}")


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
