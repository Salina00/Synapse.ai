import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from app.audio.speech_recognizer import SpeechRecognizer


def test_speech_recognizer_missing_model_raises(tmp_path: Path):
    missing = tmp_path / "does-not-exist"
    with pytest.raises(FileNotFoundError):
        SpeechRecognizer(model_path=missing)


def test_speech_recognizer_empty_audio_returns_empty(tmp_path: Path):
    model_dir = tmp_path / "fake-model"
    model_dir.mkdir()

    with patch("app.audio.speech_recognizer.Model"):
        recognizer = SpeechRecognizer(model_path=model_dir)
        assert recognizer.recognize(np.array([], dtype=np.int16)) == ""
        assert recognizer.recognize(None) == ""


def test_speech_recognizer_decodes_vosk_json(tmp_path: Path):
    model_dir = tmp_path / "fake-model"
    model_dir.mkdir()

    fake_kaldi = MagicMock()
    fake_kaldi.FinalResult.return_value = json.dumps({"text": " open calculator "})

    with (
        patch("app.audio.speech_recognizer.Model"),
        patch("app.audio.speech_recognizer.KaldiRecognizer", return_value=fake_kaldi),
    ):
        recognizer = SpeechRecognizer(model_path=model_dir)
        audio = np.zeros(1600, dtype=np.int16)
        assert recognizer.recognize(audio) == "open calculator"


if __name__ == "__main__":
    from app.audio.voice_listener import VoiceListener
    from app.intelligence.instruction_manager import InstructionManager

    manager = InstructionManager()
    listener = VoiceListener(duration=5)
    recognizer = SpeechRecognizer()

    audio = listener.capture_audio()
    text = recognizer.recognize(audio)
    if text.strip():
        version = manager.update_instruction(text)
        print("\n--- Instruction Updated ---")
        print("Current instruction:", text)
        print("Instruction version:", version)
    else:
        print("\nNo speech recognized.")
