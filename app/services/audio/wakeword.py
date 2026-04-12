import numpy as np
from openwakeword.model import Model


class WakeWordDetector:
    def __init__(self, wake_word_name: str = "alexa") -> None:
        self.model = Model(wakeword_models=[wake_word_name])
        self.wake_word_name = wake_word_name

    def process_chunk(self, audio_bytes: bytes) -> bool:
        """Check a chunk of 16-bit PCM audio for the wake word.

        Best results with 1280-sample (80 ms at 16 kHz) chunks.
        """
        audio_array = np.frombuffer(audio_bytes, dtype=np.int16)
        predictions = self.model.predict(audio_array)
        score = predictions.get(self.wake_word_name, 0.0)
        return score > 0.5
