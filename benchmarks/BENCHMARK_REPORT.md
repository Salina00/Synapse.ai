# Synapse Benchmark Report

- **Generated:** 2026-12-23 11:30:01
- **Backend:** `mock` (`simulated-delay`)
- **Simulated Mock Inference:** Yes (simulated delay only; NO real visual understanding)
- **Capture Source:** ScreenCapture (MSS primary monitor)
- **Duration per Run:** 6.0 s
- **Repetitions per Mode:** 3
- **Concurrent Capture Interval:** 0.10 s
- **Mock Delay (if applicable):** 1.00 s

## Mean Comparison Table

| Metric | Sequential (mean ± sd) | Concurrent (mean ± sd) |
|---|---:|---:|
| Total execution time (s) | 6.56 ± 0.16 | 6.09 ± 0.01 |
| Frames captured | 6.0 ± 0.0 | 33.3 ± 0.6 |
| Frames processed | 6.0 ± 0.0 | 6.0 ± 0.0 |
| Frames dropped | 0.0 ± 0.0 | 26.3 ± 0.6 |
| Processing throughput (FPS) | 0.91 ± 0.02 | 0.99 ± 0.00 |
| Average inference time (s) | 1.0007 ± 0.0001 | 1.0014 ± 0.0018 |
| Average queue delay (s) | 0.0000 ± 0.0000 | 0.0593 ± 0.0168 |
| Average frame age (s) | 1.0007 ± 0.0001 | 1.0616 ± 0.0182 |
| P95 inference latency (s) | 1.0013 ± 0.0003 | 1.0053 ± 0.0080 |

## Interpretation

- **Throughput:** With a single inference worker, total frames processed per second is bounded by inference latency in both modes.
- **Screen Freshness & Backpressure:** The concurrent pipeline keeps observing the screen while inference runs. The latest-frame-wins queue (`maxsize=1`) drops stale pending frames so the next inference always receives a recent screen snapshot instead of working through an outdated backlog.
- **Queue Delay Definition:** Both sequential and concurrent benchmarks record `captured_at` immediately *after* screenshot capture completes, so `queue_delay` strictly measures post-capture wait time before inference starts (excluding MSS capture duration). As expected, sequential `queue_delay` is near `0.0000 s`, while concurrent `queue_delay` reflects actual time spent waiting in the 1-slot queue.
- **Honest Caveat:** When running with `MockVisionAgent`, these numbers measure orchestration, capture, queueing, and validation overhead under a fixed simulated delay — they do **not** represent real vision-language model latency or visual reasoning accuracy.
