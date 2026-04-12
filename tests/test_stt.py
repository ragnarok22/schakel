from unittest.mock import MagicMock, patch

import numpy as np

from app.services.audio.stt import SpeechToText


def _make_segment(text: str) -> MagicMock:
    seg = MagicMock()
    seg.text = text
    return seg


@patch("app.services.audio.stt.WhisperModel")
def test_transcribe_returns_joined_text(mock_whisper_class):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (
        iter([_make_segment(" hola"), _make_segment(" mundo")]),
        None,
    )
    mock_whisper_class.return_value = mock_model

    stt = SpeechToText(model_size="tiny", language="es")
    audio = np.zeros(16000, dtype=np.int16).tobytes()

    result = stt.transcribe(audio)

    assert result == "hola mundo"
    mock_model.transcribe.assert_called_once()
    call_kwargs = mock_model.transcribe.call_args
    assert call_kwargs.kwargs["language"] == "es"
    assert call_kwargs.kwargs["beam_size"] == 5


@patch("app.services.audio.stt.WhisperModel")
def test_transcribe_empty_audio_returns_empty_string(mock_whisper_class):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (iter([]), None)
    mock_whisper_class.return_value = mock_model

    stt = SpeechToText(model_size="tiny", language="es")
    audio = np.zeros(100, dtype=np.int16).tobytes()

    result = stt.transcribe(audio)

    assert result == ""


@patch("app.services.audio.stt.WhisperModel")
def test_transcribe_single_segment(mock_whisper_class):
    mock_model = MagicMock()
    mock_model.transcribe.return_value = (
        iter([_make_segment(" enciende la luz ")]),
        None,
    )
    mock_whisper_class.return_value = mock_model

    stt = SpeechToText(model_size="tiny", language="es")
    audio = np.zeros(16000, dtype=np.int16).tobytes()

    result = stt.transcribe(audio)

    assert result == "enciende la luz"
