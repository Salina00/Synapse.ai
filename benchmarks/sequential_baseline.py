import argparse
import time
from typing import Any, Dict, List, Optional

from app.intelligence.metrics import MetricsCalculator
from app.intelligence.vision_agent import create_vision_agent
from app.perception.screen_capture import ScreenCapture


DEFAULT_INSTRUCTION = "describe what is visible on my screen"


def run_sequential_benchmark(
    duration: float = 8.0,
    backend: str = "mock",
    model: Optional[str] = None,
    inference_delay: float = 2.0,
    capture_override: Optional[Any] = None,
    agent_override: Optional[Any] = None,
) -> Dict[str, Any]:
    capture = capture_override if capture_override is not None else ScreenCapture()
    if agent_override is not None:
        agent = agent_override
        backend_status = f"Using {type(agent).__name__}."
    else:
        agent, backend_status = create_vision_agent(
            backend=backend,
            model=model,
            delay=inference_delay,
        )

    processed_frames = 0
    captured_frames = 0
    measurements: List[Dict[str, float]] = []

    start_time = time.monotonic()
    print(f"Starting sequential benchmark ({duration:.1f}s)... {backend_status}")

    while time.monotonic() - start_time < duration:
        # Capture screenshot; record captured_at AFTER capture completes so
        # queue_delay matches ScreenObserver/InferenceConsumer (pure post-capture
        # wait time before inference starts, excluding MSS capture duration).
        image = capture.capture()
        captured_at = time.monotonic()
        captured_frames += 1

        # Process screenshot sequentially before capturing the next one
        processing_started = time.monotonic()
        queue_delay = max(0.0, processing_started - captured_at)

        result = agent.analyze(image, DEFAULT_INSTRUCTION)
        inference_time = float(result.get("inference_time", 0.0))
        frame_age = max(0.0, time.monotonic() - captured_at)

        processed_frames += 1
        measurements.append({
            "frame": float(captured_frames),
            "queue_delay": queue_delay,
            "inference_time": inference_time,
            "frame_age": frame_age,
        })
        print(f"Processed frame: {processed_frames}")

    total_time = max(0.0, time.monotonic() - start_time)
    calculator = MetricsCalculator(measurements)
    report = calculator.generate_report(total_time=total_time)

    summary: Dict[str, Any] = {
        "mode": "sequential",
        "backend": getattr(agent, "backend_name", type(agent).__name__),
        "model": getattr(agent, "model_name", "unknown"),
        "is_mock": bool(getattr(agent, "is_mock", False)),
        "total_time": total_time,
        "frames_captured": captured_frames,
        "frames_processed": processed_frames,
        "frames_dropped": 0,
        "throughput_fps": report.get("throughput_fps", 0.0),
        "average_inference": report["average_inference"],
        "average_queue_delay": report["average_queue_delay"],
        "average_frame_age": report["average_frame_age"],
        "p95_inference": report["p95_inference"],
        "measurements": measurements,
    }

    print("\n--- Sequential Benchmark Results ---")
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
    parser = argparse.ArgumentParser(description="Synapse sequential baseline benchmark")
    parser.add_argument("--duration", type=float, default=8.0)
    parser.add_argument("--backend", choices=["auto", "mock", "ollama"], default="mock")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--delay", type=float, default=2.0)
    args = parser.parse_args()
    run_sequential_benchmark(
        duration=args.duration,
        backend=args.backend,
        model=args.model,
        inference_delay=args.delay,
    )


if __name__ == "__main__":
    main()

