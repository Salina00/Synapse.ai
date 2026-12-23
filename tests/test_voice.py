from unittest.mock import patch

import numpy as np

from app.audio.voice_listener import VoiceListener


def test_voice_listener_capture_audio_uses_default_device():
    fake_audio = np.zeros((1600, 1), dtype=np.int16)

    with (
        patch("app.audio.voice_listener.sd.rec", return_value=fake_audio) as mock_rec,
        patch("app.audio.voice_listener.sd.wait") as mock_wait,
    ):
        listener = VoiceListener(duration=0.1, sample_rate=16000)
        result = listener.capture_audio()

    assert result.shape == (1600,)
    assert result.dtype == np.int16
    assert mock_rec.call_args.kwargs["device"] is None
    mock_wait.assert_called_once()


def test_voice_listener_stop_returns_empty_array():
    fake_audio = np.zeros((16000, 1), dtype=np.int16)

    with (
        patch("app.audio.voice_listener.sd.rec", return_value=fake_audio),
        patch("app.audio.voice_listener.sd.stop") as mock_stop,
    ):
        listener = VoiceListener(duration=5.0, sample_rate=16000)
        with patch.object(
            listener._stop_requested,
            "wait",
            side_effect=lambda timeout: listener._stop_requested.set(),
        ):
            result = listener.capture_audio()

    assert len(result) == 0
    mock_stop.assert_called()


def test_voice_listener_stop_before_capture_does_not_record():
    with (
        patch("app.audio.voice_listener.sd.rec") as mock_rec,
        patch("app.audio.voice_listener.sd.stop") as mock_stop,
    ):
        listener = VoiceListener(duration=5.0, sample_rate=16000)
        listener.stop()
        result = listener.capture_audio()

    assert len(result) == 0
    mock_stop.assert_called_once()
    mock_rec.assert_not_called()


def test_voice_listener_reset_allows_reuse():
    fake_audio = np.zeros((1600, 1), dtype=np.int16)

    with (
        patch("app.audio.voice_listener.sd.rec", return_value=fake_audio) as mock_rec,
        patch("app.audio.voice_listener.sd.stop"),
        patch("app.audio.voice_listener.sd.wait"),
    ):
        listener = VoiceListener(duration=0.1, sample_rate=16000)
        listener.stop()
        assert len(listener.capture_audio()) == 0
        mock_rec.assert_not_called()

        listener.reset()
        result = listener.capture_audio()

    assert result.shape == (1600,)
    mock_rec.assert_called_once()


if __name__ == "__main__":
    listener = VoiceListener(duration=5)
    audio = listener.capture_audio()
    print("Audio shape:", audio.shape)
    print("Audio data type:", audio.dtype)
    print("Total samples:", len(audio))
