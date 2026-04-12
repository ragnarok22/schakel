from unittest.mock import AsyncMock, MagicMock

import numpy as np
from fastapi.testclient import TestClient

from app.main import RECORDING_LIMIT, app
from app.schemas.models import Intent, RouterResponse


def _setup_mocks(ww_side_effect, stt_return="enciende la luz"):
    mock_ww = MagicMock()
    mock_ww.process_chunk.side_effect = ww_side_effect

    mock_stt = MagicMock()
    mock_stt.transcribe.return_value = stt_return

    mock_router = AsyncMock()
    mock_router.route.return_value = RouterResponse(
        intent=Intent.DOMOTICA, text="Hecho."
    )

    mock_tts = MagicMock()
    mock_tts.synthesize.return_value = b"\x00" * 1000

    app.state.ww_detector = mock_ww
    app.state.stt_engine = mock_stt
    app.state.router = mock_router
    app.state.tts_engine = mock_tts
    app.state.config = MagicMock()
    app.state.config.audio.wake_word = "alexa"

    return mock_ww, mock_stt, mock_router, mock_tts


def test_stays_listening_without_wake_word():
    mock_ww, mock_stt, _, _ = _setup_mocks(ww_side_effect=[False, False, False])

    client = TestClient(app)
    chunk = np.zeros(1280, dtype=np.int16).tobytes()

    with client.websocket_connect("/ws/audio") as ws:
        for _ in range(3):
            ws.send_bytes(chunk)

    assert mock_ww.process_chunk.call_count == 3
    mock_stt.transcribe.assert_not_called()


def test_wake_word_triggers_recording_and_transcription():
    mock_ww, mock_stt, _, _ = _setup_mocks(
        ww_side_effect=[False, True],
        stt_return="enciende la luz",
    )

    client = TestClient(app)
    chunk = np.zeros(1280, dtype=np.int16).tobytes()

    with client.websocket_connect("/ws/audio") as ws:
        ws.send_bytes(chunk)  # LISTENING, no detect
        ws.send_bytes(chunk)  # LISTENING, wake word detected -> RECORDING
        ws.send_bytes(b"\x00" * RECORDING_LIMIT)  # fills buffer -> transcribe

    mock_stt.transcribe.assert_called_once()


def test_transcription_error_resets_to_listening():
    mock_ww = MagicMock()
    # First call: no detect, second: detect, then after reset: no detect
    mock_ww.process_chunk.side_effect = [False, True, False]

    mock_stt = MagicMock()
    mock_stt.transcribe.side_effect = RuntimeError("model error")

    app.state.ww_detector = mock_ww
    app.state.stt_engine = mock_stt
    app.state.router = AsyncMock()
    app.state.tts_engine = MagicMock()
    app.state.config = MagicMock()
    app.state.config.audio.wake_word = "alexa"

    client = TestClient(app)
    chunk = np.zeros(1280, dtype=np.int16).tobytes()

    with client.websocket_connect("/ws/audio") as ws:
        ws.send_bytes(chunk)  # LISTENING
        ws.send_bytes(chunk)  # wake word -> RECORDING
        ws.send_bytes(b"\x00" * RECORDING_LIMIT)  # transcribe fails
        ws.send_bytes(chunk)  # back to LISTENING (should not crash)

    # Despite the error, we should be back in LISTENING and processing chunks
    assert mock_ww.process_chunk.call_count == 3


def test_full_pipeline_transcribe_route_tts_send():
    mock_ww, mock_stt, mock_router, mock_tts = _setup_mocks(
        ww_side_effect=[True],
        stt_return="apaga la luz",
    )
    mock_router.route.return_value = RouterResponse(
        intent=Intent.DOMOTICA, text="Luz apagada."
    )
    mock_tts.synthesize.return_value = b"\x00\x01" * 500

    client = TestClient(app)

    with client.websocket_connect("/ws/audio") as ws:
        ws.send_bytes(b"\x00" * 1280)  # wake word detected -> RECORDING
        ws.send_bytes(b"\x00" * RECORDING_LIMIT)  # fills buffer -> pipeline
        audio_back = ws.receive_bytes()

    mock_stt.transcribe.assert_called_once()
    mock_router.route.assert_called_once_with("apaga la luz")
    mock_tts.synthesize.assert_called_once_with("Luz apagada.")
    assert audio_back == b"\x00\x01" * 500
