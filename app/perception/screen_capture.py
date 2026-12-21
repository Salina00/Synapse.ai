import mss # captures screeshots
from PIL import Image # allows manipulating images
from datetime import datetime # It helps us work with dates and times.
from pathlib import Path # It helps us work with file and folder paths.

class ScreenCapture:

    def __init__(self): # this method runs automatically when we create object of class
    # self refers to the current object.
        #directory where screenshouts will be stored
        self.screeshot_dir = Path("screenshots")
        self.screeshot_dir.mkdir(exist_ok=True)

    def capture(self): # captures primary monitor
        """ capture the primary monitor and return a PIL Image"""
        with mss.mss() as screen:
            monitor = screen.monitors[1] # because we want to capture the primary physical display in our current implementation.
            screenshot = screen.grab(monitor)

            image = Image.frombytes( # converts row pixel data into a image object
                "RGB",
                screenshot.size,
                screenshot.rgb
            ) # Because MSS captures screen pixels, and Pillow gives us convenient functionality to work with those pixels, such as saving the image as PNG.
        return image
    def save(self, image): # saves the screenshot in png
        """ save the captured image with timestamp"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = self.screeshot_dir / f"screen_{timestamp}.png"
        image.save(file_path)
        return file_path
    # screen.monitors[0] for the combined virtual desktop.
    # screen.monitors[1] for the first physical monitor.