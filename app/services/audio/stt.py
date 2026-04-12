import numpy as np
from faster_whisper import WhisperModel


class SpeechToText:
    def __init__(self, model_size: str = "tiny", language: str = "es") -> None:
        self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
        self.language = language

    def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe 16-bit PCM audio bytes to text."""
        audio_array = (
            np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        )
        segments, _ = self.model.transcribe(
            audio_array,
            beam_size=5,
            language=self.language,
        )
        return " ".join(segment.text for segment in segments).strip()
