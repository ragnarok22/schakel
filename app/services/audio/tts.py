import io
import wave

import numpy as np
from piper import PiperVoice


class TextToSpeech:
    def __init__(self, voice_model: str = "es_ES-davefx-medium.onnx") -> None:
        self.voice = PiperVoice.load(voice_model, use_cuda=False)
        self._model_sample_rate: int = self.voice.config.sample_rate
        self._target_sample_rate: int = 16000

    def synthesize(self, text: str) -> bytes:
        """Convert text to 16-bit PCM audio bytes at 16 kHz mono."""
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            self.voice.synthesize(text, wav_file, sentence_silence=0.2)

        wav_buffer.seek(0)
        with wave.open(wav_buffer, "rb") as wav_file:
            pcm_bytes = wav_file.readframes(wav_file.getnframes())

        if self._model_sample_rate != self._target_sample_rate:
            pcm_bytes = self._resample(pcm_bytes)

        return pcm_bytes

    def _resample(self, pcm_bytes: bytes) -> bytes:
        """Resample 16-bit PCM from model sample rate to 16 kHz."""
        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32)
        ratio = self._target_sample_rate / self._model_sample_rate
        target_length = int(len(samples) * ratio)
        indices = np.linspace(0, len(samples) - 1, target_length)
        resampled = np.interp(indices, np.arange(len(samples)), samples)
        return resampled.astype(np.int16).tobytes()
