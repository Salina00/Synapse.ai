from datetime import datetime
from pathlib import Path

import mss
from PIL import Image


class ScreenCapture:

    def __init__(self, screenshot_dir: str = "screenshots") -> None:
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(exist_ok=True)

    def capture(self) -> Image.Image:
        """Capture the primary monitor and return a PIL Image."""
        with mss.mss() as screen:
            monitor_index = 1 if len(screen.monitors) > 1 else 0
            monitor = screen.monitors[monitor_index]
            screenshot = screen.grab(monitor)

            image = Image.frombytes(
                "RGB",
                screenshot.size,
                screenshot.rgb,
            )
        return image

    def save(self, image: Image.Image) -> Path:
        """Save the captured image with a timestamp."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = self.screenshot_dir / f"screen_{timestamp}.png"
        image.save(file_path)
        return file_path
