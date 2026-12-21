import time

from app.perception.screen_capture import ScreenCapture
from app.intelligence.vision_agent import MockVisionAgent

def run_sequential_benchmark():

    capture = ScreenCapture()
    agent = MockVisionAgent()

    processed_frames = 0

    start_time = time.monotonic()
    print("starting sequential benchmark....")

    while time.monotonic() - start_time < 7:

        #capture screenshot
        image = capture.capture()

        #process screenshot before capturing another

        result = agent.analyze(
            image,
            "Describe what is visible on my screen."
        )

        processed_frames += 1

        print(f"Processed frame: {processed_frames}")

    total_time = time.monotonic() - start_time

    print("\n--- Sequential Benchmark Results ---")

    print(f"Processed frames: {processed_frames}")

    print(f"Total execution time: {total_time:.2f} seconds")

    print(
        f"Processing throughput: "
        f"{processed_frames / total_time:.2f} frames/second"
    )


if __name__ == "__main__":
    run_sequential_benchmark()
