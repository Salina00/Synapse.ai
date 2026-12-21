import asyncio
import time

from app.perception.screen_observer import ScreenObserver
from app.intelligence.inference_consumer import InferenceConsumer
from app.intelligence.metrics import MetricsCalculator

async def run_concurrent_benchmark():

    #create observer and consumer
    observer = ScreenObserver(interval=0.1)
    consumer = InferenceConsumer(observer)
    stop_event = asyncio.Event()

    # start both tasks independently
    observer_task = asyncio.create_task(
        observer.run(stop_event)
    )
    consumer_task = asyncio.create_task(
        consumer.run(stop_event)
    )
    start_time = time.monotonic()

    print("starting concurrent benchmark....")

    try:
        await asyncio.sleep(7)
    finally:
        stop_event.set()

        await asyncio.gather(
            observer_task,
            consumer_task
        )

    total_time = time.monotonic()-start_time

    # display benchmark results
    print("\n--- Concurrent Benchmark Results ---")

    print(f"Frames Captured: {observer.sequence}")
    print(f"Frames processed: {consumer.processed_frames}")

    print(f"Frames dropped: {observer.dropped_frames}")

    print(f"Total execution time: {total_time:.2f} seconds")

    print(
        f"Processing throughput: "
        f"{consumer.processed_frames / total_time:.2f} frames/second"
    )

    # Generate latency report
    calculator = MetricsCalculator(consumer.metrics)

    report = calculator.generate_report()

    print("\n--- Performance Report ---")

    for metric, value in report.items():

        print(f"{metric}: {value:.4f} seconds")


if __name__ == "__main__":
    asyncio.run(run_concurrent_benchmark())
