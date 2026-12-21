import asyncio
import time
from dataclasses import dataclass
from PIL import Image


from app.perception.screen_capture import ScreenCapture

@dataclass # makes it easier to create objects that primarily store data
class ScreenFrame:
    image: Image.Image # actual image
    captured_at: float # when the screenshot was captured
    sequence: int # screenshot number: 1,2,3...

class ScreenObserver:

    def __init__(self, interval=0.5):
        self.capture = ScreenCapture()
        self.interval = interval

        self.frames = asyncio.Queue(maxsize=1) # latest frame queue

        self.sequence = 0
        self.dropped_frames = 0

    async def run(self, stop_event):
        while not stop_event.is_set(): # The observer continues capturing until another part of the application signals it to stop.
            image = await asyncio.to_thread(
                self.capture.capture
            )
            self.sequence += 1

            frame = ScreenFrame(
                image = image,
                captured_at=time.monotonic(),
                sequence=self.sequence
            )

            if self.frames.full():
                self.frames.get_nowait()
                self.dropped_frames += 1

            self.frames.put_nowait(frame)
            # this removes an older pending frame before adding the newest one


            await asyncio.sleep(self.interval)

    async def get_latest_frame(self): # Another component, such as our AI inference coordinator, can use this method to receive the next available frame.
        return await self.frames.get()