import asyncio
import time

from app.intelligence.vision_agent import MockVisionAgent
from app.execution.action_validator import (
    ActionRequest,
    ActionValidator
)

class InferenceConsumer:
    def __init__(self, observer): # constructor
        self.observer = observer
        self.agent = MockVisionAgent()
        self.validator = ActionValidator(max_frame_age=3.0)
        self.instruction_version = 1 # represents first active user instruction

        self.processed_frames = 0

        # storing performance measurements
        self.metrics = []

    async def run(self, stop_event):
        while not stop_event.is_set(): # continuous processing

            #wait for the newest available screenshot
            try:
                frame = await asyncio.wait_for(
                    self.observer.get_latest_frame(),
                    timeout=0.2
                )
            except asyncio.TimeoutError:
                continue

            # record when processing begins
            processing_started = time.monotonic()

            # calculate how long the frame waited
            queue_delay = processing_started - frame.captured_at

            print(f"\nProcessing Frame: {frame.sequence}")
            # Run blocking AI inference in a worker thread
            result = await asyncio.to_thread(
                self.agent.analyze,
                frame.image,
                "Describe what is visible on my screen."
            )
            # Create a proposed action using the processed frame
            action = ActionRequest(
                action_type="describe",
                frame_sequence=frame.sequence,
                frame_captured_at=frame.captured_at,
                instruction_version=self.instruction_version
            )
            # Validate the proposed action
            is_valid, validation_message = self.validator.validate(
                action=action,
                current_frame_sequence=self.observer.sequence,
                current_instruction_version=self.instruction_version,
                screen_width=frame.image.width,
                screen_height=frame.image.height
            )

            if is_valid:
                print(f"Action accepted: {validation_message}")
            else:
                print(f"Action rejected: {validation_message}")
            # record when inference finishes
            processing_finished = time.monotonic()

            self.processed_frames += 1

            # Calculate screenshot age after inference
            frame_age = time.monotonic() - frame.captured_at

            # save measurements
            measurements = {
                "frame": frame.sequence,
                "queue_delay": queue_delay,
                "inference_time": result["inference_time"],
                "frame_age": frame_age
            }
            self.metrics.append(measurements)
            print("AI Response:")
            print(result["response"])

            print(f"Queue delay: {queue_delay:.4f} seconds")
            print(
                f"Inference time: "
                f"{result['inference_time']:.4f} seconds"
            )

            print(f"Frame age: {frame_age:.4f} seconds")

            print(f"Processed frames: {self.processed_frames}")
