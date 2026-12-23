# Synapse

**See. Listen. Understand. Act.**

Synapse is a low-latency, local-first computer-use AI agent prototype built with Python and `asyncio`. It continuously observes the screen, accepts offline voice commands via Vosk, filters and maps them to structured actions, validates safety and freshness constraints, and safely executes allowlisted Windows applications.

---

- **Documentation:** See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design & Scogo AI challenge answers, and [BENCHMARKS.md](BENCHMARKS.md) for measured real `moondream:latest` (100% GPU), direct `open_app` (`1.5 ms`), and mock baseline results.

---

## Problem Statement

Naive computer-use agents run screen capture, AI inference, and action execution sequentially. When inference is slow, the agent operates on stale screenshots, misses instruction changes made mid-inference, and blocks microphone input. Furthermore, connecting raw speech recognition directly to shell execution creates serious safety risks.

## Project Objectives

1. Decouple continuous screen observation, voice input, inference, and execution using `asyncio`.
2. Prevent stale-backlog buildup using a latest-frame-wins bounded queue (`maxsize=1`).
3. Enforce strict command filtering, allowlisting, screenshot freshness, and instruction versioning before any action executes.
4. Provide zero-cost, offline-first operation without requiring paid cloud APIs.
5. Measure real orchestration, queueing, frame-age, and throughput metrics honestly.

---

## Features

- **Concurrent Screen Observation:** Non-blocking MSS screen capture offloaded via `asyncio.to_thread` into a `maxsize=1` latest-frame-wins queue with dropped-frame tracking.
- **Offline Voice Input:** Microphone capture (`sounddevice`, default system device, interruptible shutdown) paired with offline Vosk speech recognition (`vosk-model-small-en-us-0.15`).
- **Strict Command Filtering & Mapping:** Normalizes speech text, handles common phrasing aliases, rejects unsupported utterances, and maps only allowlisted commands (`open calculator`, `open notepad`, `describe what is visible on my screen`).
- **Thread-Safe Instruction Versioning:** Every instruction update increments a version counter (`InstructionManager`) so in-flight results from superseded instructions are rejected.
- **Defense-in-Depth Validation:** `ActionValidator` checks frame sequence monotonicity, screenshot age, instruction version consistency, click coordinate bounds (integers within screen dimensions), action type support, and application allowlist.
- **Safe Action Execution:** `ActionExecutor` executes only allowlisted executables (`calc.exe`, `notepad.exe`) without `shell=True`, verifies validation state via `execute_validated`, handles subprocess errors gracefully, and never executes arbitrary speech strings.
- **Optional Local VLM Backend:** Includes `OllamaVisionAgent` (zero extra API cost, uses local Ollama HTTP API with `moondream` recommended for 4 GB VRAM) while retaining `MockVisionAgent` as an explicit, clearly labeled fallback.
- **One-Shot App Launch Guard:** Tracks `last_executed_version` so an `open_app` instruction executes once rather than repeatedly launching windows on every subsequent frame.
- **Live Dark-Theme Dashboard:** Streamlit dashboard displaying real runtime status, current instruction, recognized command, validation/execution state, frame counters, latency metrics, trend chart, and measured benchmark comparisons.
- **Comparable Benchmarks:** Sequential vs. concurrent benchmark suite supporting repetitions, mean/standard deviation aggregation, JSON export, and Markdown report generation.

---

## Functional vs. Simulated Components

| Component | Status | Notes |
|---|---|---|
| `ScreenCapture` / `ScreenObserver` | **Functional** | Captures live primary monitor via MSS; latest-frame-wins queue with dropped-frame tracking. |
| `VoiceListener` / `SpeechRecognizer` | **Functional** | Offline audio capture (`sounddevice`) and local Vosk speech recognition (requires local model in `models/`). |
| `CommandFilter` / `ActionMapper` | **Functional** | Deterministic normalization, aliasing, allowlist filtering, and action mapping. |
| `InstructionManager` | **Functional** | Thread-safe instruction storage and monotonic versioning. |
| `ActionValidator` | **Functional** | Freshness, instruction-version, bounds, action-type, and allowlist enforcement. |
| `ActionExecutor` | **Functional** | Safe `subprocess.Popen` launch for allowlisted `calculator` (`calc.exe`) and `notepad` (`notepad.exe`); no shell execution. |
| `MetricsCalculator` | **Functional** | Computes average inference, queue delay, frame age, P95 inference latency, and throughput. |
| `dashboard/app.py` | **Functional** | Streamlit dark-theme UI reading live `runtime/synapse_state.json` and `benchmarks/benchmark_results.json`. |
| `MockVisionAgent` | **Simulated (Mock)** | Sleeps for a configurable delay (`--delay`) to test concurrency and validation. **Does NOT perform visual understanding.** |
| `OllamaVisionAgent` | **Optional Local VLM** | Calls local Ollama (`/api/generate`) with resized frames. Requires installing a vision model locally (e.g. `ollama pull moondream`). |

---

## System Architecture

```mermaid
flowchart LR
    subgraph Inputs
        S["Primary Screen (MSS)"]
        M["Microphone (sounddevice)"]
    end

    subgraph Perception & Audio
        SO["ScreenObserver\n(asyncio task)"]
        Q["Frame Queue\n(maxsize=1, latest-frame-wins)"]
        VL["VoiceListener\n(worker thread)"]
        SR["SpeechRecognizer\n(Offline Vosk)"]
    end

    subgraph Command & State
        CF["CommandFilter\n(Allowlist & Aliases)"]
        IM["InstructionManager\n(Versioned, Thread-Safe)"]
        AM["ActionMapper"]
    end

    subgraph Intelligence & Safety
        IC["InferenceConsumer\n(asyncio task)"]
        VA["Vision Agent\n(Ollama VLM or Mock Fallback)"]
        AV["ActionValidator\n(Freshness, Version, Bounds)"]
        AE["ActionExecutor\n(calc.exe / notepad.exe)"]
    end

    subgraph Observability
        MC["MetricsCalculator"]
        ST["runtime/synapse_state.json"]
        DB["Streamlit Dashboard"]
    end

    S --> SO --> Q --> IC
    M --> VL --> SR --> CF --> IM
    IM --> IC
    IC --> AM --> AV
    IC --> VA --> AV
    AV -->|Valid open_app| AE
    IC --> MC --> ST --> DB
    DB -.->|Validated Command Inbox| CF
```

---

## Technology Stack

- **Language:** Python 3.13
- **Concurrency:** `asyncio` + `asyncio.to_thread`
- **Screen Capture & Imaging:** `mss`, `Pillow`
- **Audio & Offline STT:** `sounddevice`, `numpy`, `vosk`
- **Optional Local VLM Client:** `requests` + local [Ollama](https://ollama.com/)
- **Dashboard:** `streamlit`, `pandas`
- **Testing:** `pytest`, `pytest-asyncio`, `unittest.mock`

---

## Project Structure

```text
Computer-Agent/
├── app/
│   ├── audio/
│   │   ├── speech_recognizer.py     # Offline Vosk recognizer
│   │   └── voice_listener.py        # Interruptible microphone recorder
│   ├── command/
│   │   ├── action_mapper.py         # Normalized command -> action dict
│   │   └── command_filter.py        # Allowlist & alias filtering
│   ├── execution/
│   │   ├── action_executor.py       # Safe allowlisted app launcher
│   │   └── action_validator.py      # Freshness, version & bounds checks
│   ├── intelligence/
│   │   ├── inference_consumer.py    # End-to-end orchestration loop
│   │   ├── instruction_manager.py   # Thread-safe instruction versioning
│   │   ├── metrics.py               # Latency & throughput calculator
│   │   └── vision_agent.py          # MockVisionAgent & optional OllamaVisionAgent
│   ├── perception/
│   │   ├── screen_capture.py        # MSS primary monitor capture
│   │   └── screen_observer.py       # Async observer + latest-frame-wins queue
│   └── main.py                      # CLI entry point & runtime state publisher
├── benchmarks/
│   ├── sequential_baseline.py       # Sequential capture + inference benchmark
│   ├── concurrent_benchmark.py      # Concurrent observer + consumer benchmark
│   ├── results.py                   # Multi-run comparison & report generator
│   ├── benchmark_results.json       # Measured JSON output
│   └── BENCHMARK_REPORT.md          # Generated comparison report
├── dashboard/
│   └── app.py                       # Dark-theme Streamlit telemetry dashboard
├── tests/
│   ├── test_action_executor.py
│   ├── test_action_mapper.py
│   ├── test_action_validator.py
│   ├── test_command_filter.py
│   ├── test_end_to_end.py
│   ├── test_instruction_change.py
│   ├── test_speech_recognizer.py
│   └── test_voice.py
├── pytest.ini
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Installation & Environment Setup (Windows)

### 1. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Vosk offline speech model

Place the English small Vosk model (`vosk-model-small-en-us-0.15`) at:

```text
models/vosk-model-small-en-us-0.15/
```

The `models/` directory is excluded via `.gitignore` so large binaries are not committed.

### 4. Optional local vision model (4 GB VRAM assessment)

On the tested hardware (**Intel Core i7-12700H, NVIDIA RTX 3050 Laptop GPU 4 GB VRAM, 16 GB RAM, Windows**):

- Local **Ollama** is installed with `llama3.1:8b` (text-only, 4.9 GB). Because it has no vision encoder and exceeds 4 GB VRAM, it cannot be used for screenshot understanding.
- **`moondream:latest` (1.2 GB, 100% GPU)** is installed and verified locally on this RTX 3050 Laptop GPU (4 GB VRAM): **`0.6369 s` avg inference / `0.7059 s` P95 / `0.6919 s` avg frame age (`1.55 FPS`)** warm (`384 px`, `num_predict=40`, persistent HTTP `Session`, `keep_alive="10m"`). Initial cold load takes ~65 s.
- **`qwen2.5vl:3b`** is an optional larger alternative for denser OCR, though tight on 4 GB VRAM.

To enable real local visual inference without paid APIs:

```powershell
ollama pull moondream
python -m app.main --backend ollama --model moondream
```

Without a pulled Ollama vision model, `--backend auto` explicitly falls back to `MockVisionAgent` and logs a warning that no actual visual understanding is being performed.

---

## How to Run Synapse

### Default run (auto backend + voice if available, 20 seconds)

```powershell
python -m app.main
```

### Without microphone (useful for testing or dashboard demos)

```powershell
python -m app.main --no-voice --duration 60 --backend mock --delay 1.0
```

### Continuous run until stopped

```powershell
python -m app.main --duration 0 --backend auto
```

### Launch the Streamlit dashboard

```powershell
streamlit run dashboard/app.py
```

From the dashboard sidebar you can start/stop Synapse, toggle voice input, switch backends, inspect real live metrics, and send validated commands (`open calculator`, `open notepad`, `describe what is visible on my screen`).

---

## How to Run Tests

All automated tests use mocks for subprocess execution, microphone input, and HTTP requests so they run safely without launching apps or recording audio:

```powershell
pytest -v
```

Latest verified result: **59 passed in 9.70s**.

---

## Benchmark Methodology & Results

Both `sequential_baseline.py` and `concurrent_benchmark.py` were run against live MSS capture (`1920x1080`) using identical settings:

```powershell
python -m benchmarks.results --duration 6.0 --repetitions 3 --delay 1.0 --interval 0.1 --backend mock
```

- **Backend:** `MockVisionAgent` (`simulated-delay`, **1.00 s simulated delay — no real visual understanding**)
- **Capture source:** Live MSS primary monitor (`1920x1080`)
- **Duration per run:** 6.0 s
- **Repetitions per mode:** 3
- **Concurrent capture interval:** 0.10 s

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

### Key Takeaways

- With a single inference worker, throughput is bounded by inference latency (~1.0 s/frame) in both modes.
- **Queue Delay Definition:** Both modes record `captured_at` immediately *after* screenshot capture finishes, so `queue_delay` measures pure post-capture wait time before inference starts (excluding MSS capture time). Sequential `queue_delay` is therefore `0.0000 s`, while concurrent `queue_delay` (`0.0593 s`) reflects actual time spent waiting in the 1-slot queue.
- In concurrent mode, the observer captured **33.3 frames** on average while inference ran and dropped **26.3 older pending frames**, ensuring the consumer always picked up a fresh screen state instead of processing an outdated backlog.
- Concurrent execution stopped cleanly right at the 6.09 s mark (vs. 6.56 s for sequential, which finishes the current blocking iteration before checking the loop timer).
- **Important:** These numbers benchmark capture, queueing, orchestration, and validation overhead with a fixed 1.0 s mock delay. They do **not** reflect real VLM inference latency.

---

## Limitations

1. **Cold Model Load Latency:** `moondream:latest` takes ~65 s to load into VRAM on the first request after idle; once warm, concurrent inference averages **`0.6369 s`** (`0.7059 s` P95, 100% GPU, 1.2 GB). Without an installed Ollama vision model, `--backend auto` falls back explicitly to `MockVisionAgent`.
2. **Limited Supported Actions:** Only `open calculator`, `open notepad`, and `describe what is visible on my screen` are currently enabled. General GUI clicking/typing is intentionally not executed yet (though click validation exists in `ActionValidator`).
3. **Windows-Focused Execution:** Application launch commands (`calc.exe`, `notepad.exe`) target Windows.
4. **Offline Speech Model Accuracy:** `vosk-model-small-en-us-0.15` is lightweight and fast offline, but sensitive to background noise and phrasing outside the allowlist/aliases.
5. **Single-Worker Inference:** Only one vision inference executes at a time, so throughput is bounded by per-frame inference duration.

---

## Future Improvements

1. Pull and benchmark `moondream` (and optionally `qwen2.5vl:3b`) via `OllamaVisionAgent` on real desktop screenshots.
2. Add lightweight frame-change detection (skip inference when the screen is unchanged).
3. Support structured UI grounding (OCR / accessibility tree via Windows UI Automation) for safer element-based actions rather than raw pixel clicks.
4. Add wake-word detection and streaming partial Vosk recognition for lower voice command latency.
5. Add explicit user confirmation prompts before introducing any higher-risk actions.
