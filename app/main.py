
import asyncio

from app.perception.screen_observer import ScreenObserver
from app.intelligence.inference_consumer import InferenceConsumer
from app.intelligence.metrics import MetricsCalculator


async def main():

    # Create the screen observer
    observer = ScreenObserver(interval=0.1)

    # Create the inference consumer
    consumer = InferenceConsumer(observer)

    # Shared shutdown signal
    stop_event = asyncio.Event()

    # Start both tasks independently
    observer_task = asyncio.create_task(
        observer.run(stop_event)
    )

    consumer_task = asyncio.create_task(
        consumer.run(stop_event)
    )

    print("Synapse is running...")

    try:
        # Let both components run for 7 seconds
        await asyncio.sleep(7)

    finally:
        print("\nStopping Synapse...")

        stop_event.set()

        await asyncio.gather(
            observer_task,
            consumer_task
        )

    # Display final statistics
    print("\n--- Synapse Statistics ---")

    print(f"Frames captured: {observer.sequence}")

    print(f"Frames processed: {consumer.processed_frames}")

    print(f"Frames dropped: {observer.dropped_frames}")

        # Generate performance report
    calculator = MetricsCalculator(consumer.metrics)

    report = calculator.generate_report()

    print("\n--- Performance Report ---")

    print(
        f"Average inference: "
        f"{report['average_inference']:.4f} seconds"
    )

    print(
        f"Average queue delay: "
        f"{report['average_queue_delay']:.4f} seconds"
    )

    print(
        f"Average frame age: "
        f"{report['average_frame_age']:.4f} seconds"
    )

    print(
        f"P95 inference latency: "
        f"{report['p95_inference']:.4f} seconds"
    )


if __name__ == "__main__":
    asyncio.run(main())
