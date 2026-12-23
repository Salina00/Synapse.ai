import json
from pathlib import Path
from typing import Any, Optional, Union

from vosk import KaldiRecognizer, Model


DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "models"
    / "vosk-model-small-en-us-0.15"
)


class SpeechRecognizer:

    def __init__(self, model_path: Optional[Union[str, Path]] = None) -> None:

        self.model_path = Path(model_path) if model_path is not None else DEFAULT_MODEL_PATH

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Vosk English model not found at: {self.model_path}"
            )

        print("Loading speech recognition model...")

        self.model = Model(str(self.model_path))

        print("Speech recognition model loaded!")

    def recognize(self, audio: Any, sample_rate: int = 16000) -> str:
        if audio is None or len(audio) == 0:
            return ""

        recognizer = KaldiRecognizer(
            self.model,
            sample_rate,
        )

        recognizer.SetWords(True)

        audio_bytes = audio.tobytes() if hasattr(audio, "tobytes") else bytes(audio)

        recognizer.AcceptWaveform(audio_bytes)

        result = json.loads(recognizer.FinalResult())

        return str(result.get("text", "")).strip()

