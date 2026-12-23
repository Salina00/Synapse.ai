import threading
from typing import Optional

import numpy as np
import sounddevice as sd


class VoiceListener:

    def __init__(
        self,
        duration: float = 5,
        sample_rate: int = 16000,
        device: Optional[int] = None,
    ) -> None:
        self.duration = duration
        self.sample_rate = sample_rate
        self.device = device
        self._stop_requested = threading.Event()

    def stop(self) -> None:
        """Signal an in-progress or pending recording to stop promptly."""
        self._stop_requested.set()
        try:
            sd.stop()
        except Exception:
            pass

    def reset(self) -> None:
        """Explicitly clear a previous stop signal before reusing the listener."""
        self._stop_requested.clear()

    def capture_audio(self) -> np.ndarray:
        if self._stop_requested.is_set():
            return np.array([], dtype=np.int16)

        print("Listening... Speak now!")

        audio = sd.rec(
            int(self.duration * self.sample_rate),
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            device=self.device,
        )

        # Wait in short intervals so stop() can interrupt recording quickly.
        poll_interval = 0.1
        waited = 0.0
        while waited < self.duration:
            if self._stop_requested.is_set():
                try:
                    sd.stop()
                except Exception:
                    pass
                return np.array([], dtype=np.int16)
            self._stop_requested.wait(timeout=poll_interval)
            waited += poll_interval

        if self._stop_requested.is_set():
            try:
                sd.stop()
            except Exception:
                pass
            return np.array([], dtype=np.int16)

        sd.wait()

        print("Audio captured successfully!")
        return audio.flatten()

