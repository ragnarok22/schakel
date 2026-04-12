import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from enum import Enum

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app.core.config import load_config
from app.services.audio.stt import SpeechToText
from app.services.audio.tts import TextToSpeech
from app.services.audio.wakeword import WakeWordDetector
from app.services.home_assistant.client import HomeAssistantClient
from app.services.llm.cloud import CloudLLM
from app.services.llm.local import LocalLLM
from app.services.llm.router import IntentRouter
from app.schemas.models import HealthResponse
from app.services.music.spotify import SpotifyClient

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
    application.state.tts_engine = TextToSpeech(
        voice_model=config.audio.tts_voice,
    )

    local_llm = LocalLLM(ollama_url=config.llm.ollama_url)
    cloud_llm = None
    if config.llm.cloud_api_key:
        cloud_llm = CloudLLM(
            provider=config.llm.cloud_provider,
            api_key=config.llm.cloud_api_key,
            base_url=config.llm.cloud_base_url,
            model=config.llm.cloud_model,
        )

    ha_client = HomeAssistantClient(
        url=config.home_assistant.url,
        token=config.home_assistant.token,
    )

    spotify_client = None
    if config.spotify.client_id:
        spotify_client = SpotifyClient(
            client_id=config.spotify.client_id,
            client_secret=config.spotify.client_secret,
            redirect_uri=config.spotify.redirect_uri,
            token_cache_path=config.spotify.token_cache_path,
        )

    application.state.router = IntentRouter(
        local_llm=local_llm,
        cloud_llm=cloud_llm,
        ha_client=ha_client,
        spotify_client=spotify_client,
        router_model=config.llm.router_model,
        domotica_model=config.llm.domotica_model,
        general_model=config.llm.general_model,
        musica_model=config.llm.musica_model,
        use_cloud=config.llm.use_cloud,
    )

    print(
        f"Schakel Voice ready on {config.server.host}:{config.server.port} "
        f"| wake_word={config.audio.wake_word} stt_model={config.audio.stt_model}"
    )
    yield


OPENAPI_TAGS = [
    {
        "name": "Health",
        "description": "Service health and readiness checks.",
    },
]

app = FastAPI(
    title="Schakel Voice",
    description=(
        "Orchestrator middleware for home automation and local voice assistance.\n\n"
        "## WebSocket\n\n"
        "**`WS /ws/audio`** — Real-time voice pipeline. Streams 16-bit PCM audio "
        "at 16 kHz mono for wake-word detection, speech-to-text, intent routing, "
        "and text-to-speech. Not shown here due to OpenAPI limitations."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=OPENAPI_TAGS,
)


@app.get("/", response_model=HealthResponse, tags=["Health"])
async def health_check():
    return HealthResponse(status="online", service="Schakel Voice")


@app.websocket("/ws/audio")
async def audio_pipeline(websocket: WebSocket):
    """Voice pipeline: wake word detection -> recording -> STT."""
    await websocket.accept()
    print("Voice satellite connected.")

    ww_detector: WakeWordDetector = websocket.app.state.ww_detector
    stt_engine: SpeechToText = websocket.app.state.stt_engine
    tts_engine: TextToSpeech = websocket.app.state.tts_engine
    router: IntentRouter = websocket.app.state.router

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

                        if text.strip():
                            result = await router.route(text)
                            print(f"Intent: {result.intent} | Response: {result.text}")

                            audio_response = await asyncio.to_thread(
                                tts_engine.synthesize, result.text
                            )
                            await websocket.send_bytes(audio_response)

                    except Exception as exc:
                        print(f"Pipeline error: {exc}")
                    finally:
                        audio_buffer = bytearray()
                        state = VoiceState.LISTENING

    except WebSocketDisconnect:
        print("Voice satellite disconnected.")
    except Exception as exc:
        print(f"Error in audio stream: {exc}")


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
