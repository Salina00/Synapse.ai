import argparse
import asyncio
import time
from typing import Any, Dict, Optional

from app.intelligence.inference_consumer import InferenceConsumer
from app.intelligence.metrics import MetricsCalculator
from app.intelligence.vision_agent import create_vision_agent
from app.perception.screen_observer import ScreenObserver


async def run_concurrent_benchmark(
    duration: float = 8.0,
    interval: float = 0.1,
    backend: str = "mock",
    model: Optional[str] = None,
    inference_delay: float = 2.0,
    max_frame_age: float = 3.0,
    capture_override: Optional[Any] = None,
    agent_override: Optional[Any] = None,
) -> Dict[str, Any]:
    if agent_override is not None:
        agent = agent_override
        backend_status = f"Using {type(agent).__name__}."
    else:
        agent, backend_status = create_vision_agent(
            backend=backend,
            model=model,
            delay=inference_delay,
        )

    observer = ScreenObserver(interval=interval, capture=capture_override)
    consumer = InferenceConsumer(
        observer=observer,
        agent=agent,
        max_frame_age=max_frame_age,
    )
    stop_event = asyncio.Event()

    start_time = time.monotonic()
    observer_task = asyncio.create_task(observer.run(stop_event))
    consumer_task = asyncio.create_task(consumer.run(stop_event))

    print(f"Starting concurrent benchmark ({duration:.1f}s)... {backend_status}")

    try:
        await asyncio.sleep(duration)
    finally:
        stop_event.set()
        await asyncio.gather(observer_task, consumer_task, return_exceptions=True)

    total_time = max(0.0, time.monotonic() - start_time)
    calculator = MetricsCalculator(consumer.metrics)
    report = calculator.generate_report(total_time=total_time)

    summary: Dict[str, Any] = {
        "mode": "concurrent",
        "backend": getattr(agent, "backend_name", type(agent).__name__),
        "model": getattr(agent, "model_name", "unknown"),
        "is_mock": bool(getattr(agent, "is_mock", False)),
        "capture_interval": interval,
        "total_time": total_time,
        "frames_captured": observer.sequence,
        "frames_processed": consumer.processed_frames,
        "frames_dropped": observer.dropped_frames,
        "throughput_fps": report.get("throughput_fps", 0.0),
        "average_inference": report["average_inference"],
        "average_queue_delay": report["average_queue_delay"],
        "average_frame_age": report["average_frame_age"],
        "p95_inference": report["p95_inference"],
        "rejected_actions": consumer.rejected_actions,
        "measurements": list(consumer.metrics),
    }

    print("\n--- Concurrent Benchmark Results ---")
    print(f"Backend: {summary['backend']} ({summary['model']}) | Mock: {summary['is_mock']}")
    print(f"Frames captured: {summary['frames_captured']}")
    print(f"Frames processed: {summary['frames_processed']}")
    print(f"Frames dropped: {summary['frames_dropped']}")
    print(f"Total execution time: {summary['total_time']:.2f} seconds")
    print(f"Processing throughput: {summary['throughput_fps']:.2f} frames/second")
    print(f"Average inference: {summary['average_inference']:.4f} seconds")
    print(f"Average queue delay: {summary['average_queue_delay']:.4f} seconds")
    print(f"Average frame age: {summary['average_frame_age']:.4f} seconds")
    print(f"P95 inference latency: {summary['p95_inference']:.4f} seconds")

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Synapse concurrent benchmark")
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument("--interval", type=float, default=0.1)
    parser.add_argument("--backend", choices=["auto", "mock", "ollama"], default="mock")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument("--max-frame-age", type=float, default=3.0)
    args = parser.parse_args()
    asyncio.run(
        run_concurrent_benchmark(
            duration=args.duration,
            interval=args.interval,
            backend=args.backend,
            model=args.model,
            inference_delay=args.delay,
            max_frame_age=args.max_frame_age,
        )
    )


if __name__ == "__main__":
    main()

