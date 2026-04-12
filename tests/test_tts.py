from unittest.mock import MagicMock, patch

import numpy as np

from app.services.audio.tts import TextToSpeech


def _write_wav_pcm(wav_file, samples: bytes, sample_rate: int) -> None:
    """Helper: write raw 16-bit mono PCM into a wave file handle."""
    wav_file.setnchannels(1)
    wav_file.setsampwidth(2)
    wav_file.setframerate(sample_rate)
    wav_file.writeframes(samples)


def _make_mock_voice(sample_rate: int = 22050, pcm_samples: bytes | None = None):
    """Create a mock PiperVoice that writes known PCM to the wav_file arg."""
    if pcm_samples is None:
        pcm_samples = np.zeros(sample_rate, dtype=np.int16).tobytes()

    mock_voice = MagicMock()
    mock_voice.config.sample_rate = sample_rate

    def fake_synthesize(text, wav_file, sentence_silence=0.0):
        _write_wav_pcm(wav_file, pcm_samples, sample_rate)

    mock_voice.synthesize.side_effect = fake_synthesize
    return mock_voice


@patch("app.services.audio.tts.PiperVoice")
def test_synthesize_returns_bytes(mock_piper_class):
    mock_piper_class.load.return_value = _make_mock_voice(sample_rate=16000)

    tts = TextToSpeech(voice_model="test.onnx")
    result = tts.synthesize("hola")

    assert isinstance(result, bytes)
    assert len(result) > 0


@patch("app.services.audio.tts.PiperVoice")
def test_synthesize_resamples_from_22050_to_16000(mock_piper_class):
    source_rate = 22050
    source_samples = np.zeros(source_rate, dtype=np.int16).tobytes()
    mock_piper_class.load.return_value = _make_mock_voice(
        sample_rate=source_rate, pcm_samples=source_samples
    )

    tts = TextToSpeech(voice_model="test.onnx")
    result = tts.synthesize("hola")

    result_sample_count = len(result) // 2  # 16-bit = 2 bytes per sample
    expected_count = int(source_rate * (16000 / source_rate))
    assert result_sample_count == expected_count


@patch("app.services.audio.tts.PiperVoice")
def test_synthesize_skips_resample_when_rates_match(mock_piper_class):
    pcm = np.ones(1600, dtype=np.int16).tobytes()
    mock_piper_class.load.return_value = _make_mock_voice(
        sample_rate=16000, pcm_samples=pcm
    )

    tts = TextToSpeech(voice_model="test.onnx")
    result = tts.synthesize("hola")

    assert result == pcm
