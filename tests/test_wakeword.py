from unittest.mock import MagicMock, patch

import numpy as np

from app.services.audio.wakeword import WakeWordDetector


@patch("app.services.audio.wakeword.Model")
def test_detects_wake_word_above_threshold(mock_model_class):
    mock_model = MagicMock()
    mock_model.predict.return_value = {"alexa": 0.8}
    mock_model_class.return_value = mock_model

    detector = WakeWordDetector(wake_word_name="alexa")
    audio = np.zeros(1280, dtype=np.int16).tobytes()

    assert detector.process_chunk(audio) is True
    mock_model.predict.assert_called_once()


@patch("app.services.audio.wakeword.Model")
def test_ignores_audio_below_threshold(mock_model_class):
    mock_model = MagicMock()
    mock_model.predict.return_value = {"alexa": 0.1}
    mock_model_class.return_value = mock_model

    detector = WakeWordDetector(wake_word_name="alexa")
    audio = np.zeros(1280, dtype=np.int16).tobytes()

    assert detector.process_chunk(audio) is False


@patch("app.services.audio.wakeword.Model")
def test_returns_false_when_wake_word_key_missing(mock_model_class):
    mock_model = MagicMock()
    mock_model.predict.return_value = {}
    mock_model_class.return_value = mock_model

    detector = WakeWordDetector(wake_word_name="alexa")
    audio = np.zeros(1280, dtype=np.int16).tobytes()

    assert detector.process_chunk(audio) is False


@patch("app.services.audio.wakeword.Model")
def test_exact_threshold_does_not_trigger(mock_model_class):
    mock_model = MagicMock()
    mock_model.predict.return_value = {"alexa": 0.5}
    mock_model_class.return_value = mock_model

    detector = WakeWordDetector(wake_word_name="alexa")
    audio = np.zeros(1280, dtype=np.int16).tobytes()

    assert detector.process_chunk(audio) is False
