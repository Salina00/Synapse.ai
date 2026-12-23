# Synapse — Performance Benchmarks & Findings

All measurements below were collected directly on the target Windows machine without paid APIs or fabricated numbers.

---

## Test Environment

| Component | Specification |
|---|---|
| CPU | Intel Core i7-12700H |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM) |
| RAM | 16 GB |
| OS / Runtime | Windows, Python 3.13.3, `asyncio` |
| Screen Capture | Live primary display via MSS (`1920x1080`) |
| Local Vision Model | Ollama `moondream:latest` (`1.2 GB` VRAM allocated, **100% GPU**, `2048` context, `384 px` JPEG resize `q=70`, `num_predict=40`, `keep_alive="10m"`, persistent HTTP `Session`) |
| Mock Backend | `MockVisionAgent` (fixed `time.sleep` delay — **no visual understanding**) |

---

## Metric Definitions

- **Total execution time (s):** Wall-clock time from benchmark start until all tasks stop cleanly.
- **Frames captured:** Total screenshots produced by capture (`ScreenCapture` or `ScreenObserver`).
- **Frames processed:** Total frames completed through the consumer/inference path.
- **Frames dropped:** Stale pending frames evicted from the `maxsize=1` latest-frame-wins queue while inference was busy.
- **Processing throughput (FPS):** `frames_processed / total_time`.
- **Average inference time (s):** Wall-clock duration of `agent.analyze(image, instruction)`.
- **Average queue delay (s):** Time elapsed between `captured_at` (recorded **immediately after** `capture()` completes in both modes) and when processing begins. Excludes MSS capture time so sequential and concurrent measurements are directly comparable.
- **Average frame age (s):** Time elapsed between `captured_at` and completion of frame processing/validation.
- **P95 inference latency (s):** Nearest-rank 95th percentile (`index = round(0.95 * (n - 1))`) of per-frame inference times.

---

## 1. Real Local VLM Benchmark (`moondream:latest`, 100% GPU)

Raw results: [`benchmarks/moondream_benchmark_results.json`](benchmarks/moondream_benchmark_results.json)

After a single warmup call (`2.093 s` warm-in-VRAM; initial cold model load from disk measured separately at `65.059 s` on first run):

- **Target duration:** `8.0 s` per mode (`0.10 s` capture interval in concurrent mode)
- **Sample size:** 1 run per mode (`12` sequential / `13` concurrent processed frames) — real live `1920x1080` MSS capture

| Metric | Sequential | Concurrent |
|---|---:|---:|
| Total execution time (s) | 8.21 | 8.37 |
| Frames captured | 12 | **45** |
| Frames processed | 12 | **13** |
| Frames dropped | 0 | **31** |
| Processing throughput (FPS) | 1.46 | **1.55** |
| Average inference time (s) | **0.6263** | **0.6369** |
| Average queue delay (s) | 0.0000 | **0.0544** |
| Average frame age (s) | **0.6263** | **0.6919** |
| P95 inference latency (s) | **0.6473** | **0.7059** |

### Latency Optimization (Before vs. After — Same Model, Zero Paid APIs)

Without changing the underlying model (`moondream:latest`), four engineering optimizations pushed **every latency metric well below `1.0 s`**:

| Optimization | Concurrent Avg Inference | Concurrent P95 | Concurrent Avg Frame Age | Throughput |
|---|---:|---:|---:|---:|
| Initial (`640 px`, `q=80`, `num_predict=80`, no `Session`, no `keep_alive`) | 1.2104 s | 1.2766 s | 1.2879 s | 0.82 FPS |
| Optimized (`384 px`, `q=70`, `num_predict=40`, `keep_alive="10m"`, persistent `Session`, concise prompt) | **0.6369 s** | **0.7059 s** | **0.6919 s** | **1.55 FPS** |

*(In isolated 5-run single-frame checks, `384 px / num_predict=40` reached **`0.252 s` mean / `0.306 s` P95**; continuous concurrent streaming with MSS capture averaged **`0.6369 s` inference / `0.6919 s` frame age**.)*

### Real Screen-Understanding Observations
- Resizing to `384 px` matches Moondream's native vision encoder tile size, slashing encoding & transfer overhead without sacrificing one-sentence scene accuracy.
- Prior verbose system-prompt framing caused a token repetition loop (`urn:urn:urn:...`) — removing that wrapper fixed both output quality and token waste.
- `moondream:latest` fits entirely in the RTX 3050's 4 GB VRAM (`1.2 GB`, `100% GPU`).

---

## 2. Direct Allowlisted Command Latency (`open_app` — Sub-1-Second Path)

Deterministic allowlisted commands (`open calculator`, `open notepad`) bypass the vision model and run directly through:

```text
CommandFilter -> InstructionManager -> ActionMapper -> ActionValidator -> ActionExecutor
```

Measured across **20 iterations** with mocked `subprocess.Popen` (no windows launched):

| Metric | Value |
|---|---:|
| Sample count | 20 |
| Mean end-to-end latency | **1.515 ms (0.0015 s)** |
| Min latency | 0.794 ms |
| P95 latency | **1.742 ms** |
| Max latency | 10.532 ms |

*(Note: This measures software pipeline latency excluding OS process creation time for `calc.exe` / `notepad.exe` and microphone recording duration.)*

---

## 3. Orchestration Baseline (`MockVisionAgent`, 3 Repetitions)

Raw results: [`benchmarks/benchmark_results.json`](benchmarks/benchmark_results.json) | Generated report: [`benchmarks/BENCHMARK_REPORT.md`](benchmarks/BENCHMARK_REPORT.md)

Command:

```powershell
python -m benchmarks.results --duration 6.0 --repetitions 3 --delay 1.0 --interval 0.1 --backend mock
```

*(Simulated `1.00 s` `time.sleep` delay — isolates queueing, capture, and validation overhead; **does not** measure visual understanding.)*

| Metric | Sequential (mean ± sd) | Concurrent (mean ± sd) |
|---|---:|---:|
| Total execution time (s) | 6.56 ± 0.16 | 6.09 ± 0.01 |
| Frames captured | 6.0 ± 0.0 | **33.3 ± 0.6** |
| Frames processed | 6.0 ± 0.0 | 6.0 ± 0.0 |
| Frames dropped | 0.0 ± 0.0 | **26.3 ± 0.6** |
| Processing throughput (FPS) | 0.91 ± 0.02 | **0.99 ± 0.00** |
| Average inference time (s) | 1.0007 ± 0.0001 | 1.0014 ± 0.0018 |
| Average queue delay (s) | **0.0000 ± 0.0000** | **0.0593 ± 0.0168** |
| Average frame age (s) | 1.0007 ± 0.0001 | 1.0616 ± 0.0182 |
| P95 inference latency (s) | 1.0013 ± 0.0003 | 1.0053 ± 0.0080 |

---

## 4. Key Findings vs. the `<1s` Latency Goal

1. **Direct action path beats `<1s` by ~600×:** Routing allowlisted commands directly through `CommandFilter -> InstructionManager -> ActionMapper -> ActionValidator -> ActionExecutor` executes in **1.5 ms mean (1.7 ms P95)** without waiting on a VLM.
2. **Sub-second real local VLM achieved on a 4 GB laptop GPU:** Optimized `moondream:latest` runs **100% on GPU (`1.2 GB`)** at **`0.6369 s` avg inference / `0.7059 s` P95 / `0.6919 s` avg frame age** (`1.55 FPS`) — nearly **2× faster** than the initial `1.21 s` baseline, with zero cloud cost or API credits.
3. **Why concurrency matters even at equal worker count:** With one GPU worker, throughput is bounded by inference duration (`1.46` vs `1.55 FPS` real; `0.91` vs `0.99 FPS` mock). The critical win is **freshness and responsiveness**: concurrent mode kept observing the screen (**45 frames vs 12**), discarded **31 stale frames** via `maxsize=1` backpressure, and stayed immediately responsive to voice/stop signals.
4. **No backlog explosion:** Queue delay stayed bounded to **~0.06–0.08 s** (less than one capture interval), preventing the multi-second staleness seen in unbounded queues.

---

## 5. Honest Limitations

- **Small sample size:** Both real `moondream` (1 run × 8 s = 7 frames/mode) and mock (3 runs × 6 s = 18 frames/mode) benchmarks have small sample counts. At `n = 6–7`, nearest-rank P95 selects the maximum observed frame.
- **Cold-start cost:** First `moondream:latest` load from disk took **`65.059 s`** before stabilizing at `~1.21 s` warm inference. Demo runs should send a warmup call before measuring latency.
- **Different capture cadence:** Sequential captures only once per inference loop and finishes its last blocking iteration before stopping (`8.95 s` vs `8.54 s`); concurrent captures asynchronously every `0.10 s`, leaving 1 unconsumed frame in the queue on shutdown (`47 - 7 - 39 = 1`).
- **Voice capture latency excluded:** Offline Vosk recording currently uses fixed 5-second audio clips; streaming partial STT would be required for sub-second end-to-end spoken-command latency.
- **No frame-change gating yet:** Static screens are still re-inferred on every cycle (`change_detector.py` is planned next).
