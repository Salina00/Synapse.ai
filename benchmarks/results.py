import argparse
import asyncio
import json
import statistics
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from benchmarks.concurrent_benchmark import run_concurrent_benchmark
from benchmarks.sequential_baseline import run_sequential_benchmark


RESULTS_JSON_PATH = Path("benchmarks/benchmark_results.json")
REPORT_MD_PATH = Path("benchmarks/BENCHMARK_REPORT.md")

NUMERIC_KEYS = (
    "total_time",
    "frames_captured",
    "frames_processed",
    "frames_dropped",
    "throughput_fps",
    "average_inference",
    "average_queue_delay",
    "average_frame_age",
    "p95_inference",
)


class SyntheticScreenCapture:
    """Deterministic fallback capture for headless/CI benchmark comparisons."""

    def __init__(self, width: int = 1280, height: int = 720) -> None:
        self._image = Image.new("RGB", (width, height), color=(24, 28, 36))

    def capture(self) -> Image.Image:
        time.sleep(0.01)
        return self._image.copy()


def aggregate_runs(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not runs:
        return {}
    aggregated: Dict[str, Any] = {
        "mode": runs[0]["mode"],
        "backend": runs[0]["backend"],
        "model": runs[0]["model"],
        "is_mock": runs[0]["is_mock"],
        "repetitions": len(runs),
        "means": {},
        "stdevs": {},
    }
    for key in NUMERIC_KEYS:
        vals = [float(r.get(key, 0.0)) for r in runs]
        aggregated["means"][key] = statistics.mean(vals)
        aggregated["stdevs"][key] = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return aggregated


def generate_markdown_report(payload: Dict[str, Any]) -> str:
    seq = payload["sequential"]["means"]
    con = payload["concurrent"]["means"]
    seq_sd = payload["sequential"]["stdevs"]
    con_sd = payload["concurrent"]["stdevs"]
    meta = payload["metadata"]

    lines = [
        "# Synapse Benchmark Report",
        "",
        f"- **Generated:** {meta['timestamp']}",
        f"- **Backend:** `{meta['backend']}` (`{meta['model']}`)",
        f"- **Simulated Mock Inference:** {'Yes (simulated delay only; NO real visual understanding)' if meta['is_mock'] else 'No (real local model)'}",
        f"- **Capture Source:** {meta['capture_source']}",
        f"- **Duration per Run:** {meta['duration_seconds']:.1f} s",
        f"- **Repetitions per Mode:** {meta['repetitions']}",
        f"- **Concurrent Capture Interval:** {meta['capture_interval']:.2f} s",
        f"- **Mock Delay (if applicable):** {meta['mock_delay']:.2f} s",
        "",
        "## Mean Comparison Table",
        "",
        "| Metric | Sequential (mean ± sd) | Concurrent (mean ± sd) |",
        "|---|---:|---:|",
        f"| Total execution time (s) | {seq['total_time']:.2f} ± {seq_sd['total_time']:.2f} | {con['total_time']:.2f} ± {con_sd['total_time']:.2f} |",
        f"| Frames captured | {seq['frames_captured']:.1f} ± {seq_sd['frames_captured']:.1f} | {con['frames_captured']:.1f} ± {con_sd['frames_captured']:.1f} |",
        f"| Frames processed | {seq['frames_processed']:.1f} ± {seq_sd['frames_processed']:.1f} | {con['frames_processed']:.1f} ± {con_sd['frames_processed']:.1f} |",
        f"| Frames dropped | {seq['frames_dropped']:.1f} ± {seq_sd['frames_dropped']:.1f} | {con['frames_dropped']:.1f} ± {con_sd['frames_dropped']:.1f} |",
        f"| Processing throughput (FPS) | {seq['throughput_fps']:.2f} ± {seq_sd['throughput_fps']:.2f} | {con['throughput_fps']:.2f} ± {con_sd['throughput_fps']:.2f} |",
        f"| Average inference time (s) | {seq['average_inference']:.4f} ± {seq_sd['average_inference']:.4f} | {con['average_inference']:.4f} ± {con_sd['average_inference']:.4f} |",
        f"| Average queue delay (s) | {seq['average_queue_delay']:.4f} ± {seq_sd['average_queue_delay']:.4f} | {con['average_queue_delay']:.4f} ± {con_sd['average_queue_delay']:.4f} |",
        f"| Average frame age (s) | {seq['average_frame_age']:.4f} ± {seq_sd['average_frame_age']:.4f} | {con['average_frame_age']:.4f} ± {con_sd['average_frame_age']:.4f} |",
        f"| P95 inference latency (s) | {seq['p95_inference']:.4f} ± {seq_sd['p95_inference']:.4f} | {con['p95_inference']:.4f} ± {con_sd['p95_inference']:.4f} |",
        "",
        "## Interpretation",
        "",
        "- **Throughput:** With a single inference worker, total frames processed per second is bounded by inference latency in both modes.",
        "- **Screen Freshness & Backpressure:** The concurrent pipeline keeps observing the screen while inference runs. The latest-frame-wins queue (`maxsize=1`) drops stale pending frames so the next inference always receives a recent screen snapshot instead of working through an outdated backlog.",
        "- **Queue Delay Definition:** Both sequential and concurrent benchmarks record `captured_at` immediately *after* screenshot capture completes, so `queue_delay` strictly measures post-capture wait time before inference starts (excluding MSS capture duration). As expected, sequential `queue_delay` is near `0.0000 s`, while concurrent `queue_delay` reflects actual time spent waiting in the 1-slot queue.",
        "- **Honest Caveat:** When running with `MockVisionAgent`, these numbers measure orchestration, capture, queueing, and validation overhead under a fixed simulated delay — they do **not** represent real vision-language model latency or visual reasoning accuracy.",
        "",
    ]
    return "\n".join(lines)


def run_comparison(
    duration: float = 8.0,
    repetitions: int = 3,
    interval: float = 0.1,
    backend: str = "mock",
    model: Optional[str] = None,
    inference_delay: float = 2.0,
    synthetic_capture: bool = False,
    output_json: Path = RESULTS_JSON_PATH,
    output_md: Path = REPORT_MD_PATH,
) -> Dict[str, Any]:
    capture_override = SyntheticScreenCapture() if synthetic_capture else None
    capture_source = (
        "SyntheticScreenCapture (1280x720 solid frame)"
        if synthetic_capture
        else "ScreenCapture (MSS primary monitor)"
    )

    seq_runs: List[Dict[str, Any]] = []
    con_runs: List[Dict[str, Any]] = []

    for i in range(1, repetitions + 1):
        print(f"\n================ Repetition {i}/{repetitions} (Sequential) ================")
        seq_res = run_sequential_benchmark(
            duration=duration,
            backend=backend,
            model=model,
            inference_delay=inference_delay,
            capture_override=capture_override,
        )
        seq_res.pop("measurements", None)
        seq_runs.append(seq_res)

        print(f"\n================ Repetition {i}/{repetitions} (Concurrent) ================")
        con_res = asyncio.run(
            run_concurrent_benchmark(
                duration=duration,
                interval=interval,
                backend=backend,
                model=model,
                inference_delay=inference_delay,
                capture_override=capture_override,
            )
        )
        con_res.pop("measurements", None)
        con_runs.append(con_res)

    payload: Dict[str, Any] = {
        "metadata": {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "backend": seq_runs[0]["backend"],
            "model": seq_runs[0]["model"],
            "is_mock": seq_runs[0]["is_mock"],
            "capture_source": capture_source,
            "duration_seconds": duration,
            "repetitions": repetitions,
            "capture_interval": interval,
            "mock_delay": inference_delay,
        },
        "sequential": aggregate_runs(seq_runs),
        "concurrent": aggregate_runs(con_runs),
        "raw_runs": {
            "sequential": seq_runs,
            "concurrent": con_runs,
        },
    }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md = generate_markdown_report(payload)
    output_md.write_text(md, encoding="utf-8")
    print(f"\nSaved benchmark JSON to: {output_json}")
    print(f"Saved benchmark report to: {output_md}")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run comparable Synapse sequential vs concurrent benchmarks.")
    parser.add_argument("--duration", type=float, default=6.0)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--interval", type=float, default=0.1)
    parser.add_argument("--backend", choices=["auto", "mock", "ollama"], default="mock")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--synthetic-capture", action="store_true")
    args = parser.parse_args()

    run_comparison(
        duration=args.duration,
        repetitions=args.repetitions,
        interval=args.interval,
        backend=args.backend,
        model=args.model,
        inference_delay=args.delay,
        synthetic_capture=args.synthetic_capture,
    )


if __name__ == "__main__":
    main()
