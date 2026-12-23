import asyncio
import time
from dataclasses import dataclass
from typing import Optional

from PIL import Image

from app.perception.screen_capture import ScreenCapture


@dataclass
class ScreenFrame:
    image: Image.Image
    captured_at: float
    sequence: int


class ScreenObserver:

    def __init__(
        self,
        interval: float = 0.5,
        capture: Optional[ScreenCapture] = None,
    ) -> None:
        self.capture = capture if capture is not None else ScreenCapture()
        self.interval = max(0.0, float(interval))

        self.frames: asyncio.Queue[ScreenFrame] = asyncio.Queue(maxsize=1)

        self.sequence: int = 0
        self.dropped_frames: int = 0
        self.capture_errors: int = 0

    async def run(self, stop_event: asyncio.Event) -> None:
        try:
            while not stop_event.is_set():
                try:
                    image = await asyncio.to_thread(self.capture.capture)
                except Exception as exc:
                    self.capture_errors += 1
                    print(f"Screen capture error: {exc}")
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=max(self.interval, 0.1))
                    except asyncio.TimeoutError:
                        pass
                    continue

                if stop_event.is_set():
                    break

                self.sequence += 1

                frame = ScreenFrame(
                    image=image,
                    captured_at=time.monotonic(),
                    sequence=self.sequence,
                )

                # Latest-frame-wins queue: discard older pending frame if consumer is busy.
                if self.frames.full():
                    try:
                        self.frames.get_nowait()
                        self.dropped_frames += 1
                    except asyncio.QueueEmpty:
                        pass

                try:
                    self.frames.put_nowait(frame)
                except asyncio.QueueFull:
                    self.dropped_frames += 1

                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=self.interval)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            pass

    async def get_latest_frame(self) -> ScreenFrame:
        return await self.frames.get()
