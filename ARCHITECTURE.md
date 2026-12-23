# Synapse — Architecture & Implementation Approach

**See. Listen. Understand. Act.**

Synapse is a local-first, concurrent computer-use AI agent designed to eliminate the blocking latency and staleness pitfalls of traditional sequential agent loops.

---

## 1. Sequential Baseline vs. Concurrent Architecture

Most computer-use agents run a single blocking loop:

```text
Capture Screenshot -> Wait for Model -> Validate/Execute Action -> Repeat
```

If model inference takes ~1–2 seconds, the agent is blind to screen updates and voice interruptions during the entire inference window.

Synapse decouples **perception**, **voice input**, **inference**, and **validation/execution** into independent concurrent tasks coordinated by `asyncio` (with blocking I/O and local model calls offloaded via `asyncio.to_thread`):

```mermaid
flowchart LR
    subgraph Inputs
        S["Primary Display (MSS 1920x1080)"]
        M["Microphone (sounddevice, 16 kHz)"]
    end

    subgraph Perception & Audio Loops
        SO["ScreenObserver\n(asyncio task, 0.1s interval)"]
        Q["Bounded Frame Queue\n(asyncio.Queue, maxsize=1)"]
        VL["VoiceListener\n(worker thread, interruptible)"]
        SR["SpeechRecognizer\n(Offline Vosk)"]
    end

    subgraph Command & State Layer
        CF["CommandFilter\n(Normalization, Aliases, Allowlist)"]
        IM["InstructionManager\n(Thread-safe RLock + Monotonic Version)"]
        AM["ActionMapper\n(Allowlisted Intent -> Structured Action)"]
    end

    subgraph Intelligence & Safety Layer
        IC["InferenceConsumer\n(asyncio task)"]
        VA["Vision Agent\n(Ollama moondream 100% GPU\nor MockVisionAgent fallback)"]
        AV["ActionValidator\n(Sequence, Frame Age, Version, Bounds)"]
        AE["ActionExecutor\n(Safe subprocess.Popen, no shell=True)"]
    end

    subgraph Observability
        MC["MetricsCalculator"]
        ST["runtime/synapse_state.json\n(atomic os.replace)"]
        DB["Streamlit Dashboard\n(Live Telemetry + Controls)"]
    end

    S --> SO --> Q --> IC
    M --> VL --> SR --> CF --> IM
    IM --> IC
    IC --> AM --> AV
    IC -->|describe actions| VA --> AV
    AV -->|valid open_app| AE
    IC --> MC --> ST --> DB
    DB -.->|runtime/synapse_command.json| CF
```

---

## 2. How Synapse Addresses the 4 Core Engineering Challenges

### Challenge 1: Backpressure (Fast Screen Stream vs. Slower Model)
- **Problem:** A display captured every `0.1s` (`~10 FPS` configured interval; ~5–6 FPS under live MSS capture overhead) outpaces a `~1.0–1.5 FPS` local vision model. An unbounded queue accumulates an ever-older backlog of stale frames.
- **Solution:** `ScreenObserver` uses an `asyncio.Queue(maxsize=1)` with a **latest-frame-wins** eviction policy. When the queue is full while inference is busy, the pending stale frame is evicted with `get_nowait()`, `dropped_frames` is incremented, and the newest frame is enqueued immediately.
- **Guarantee:** The consumer never processes an obsolete backlog; memory stays strictly bounded to at most 1 queued frame.

### Challenge 2: UI Changes While Generating Click Coordinates
- **Problem:** Even if a model predicts `(x, y)` coordinates, the screen may change before execution — clicking stale coordinates can hit the wrong button.
- **Solution:** `ActionValidator` enforces **stricter** rules for spatial `click` actions than read-only `describe` actions:
  - Rejects future frames (`frame_sequence > current_frame_sequence`).
  - Rejects expired screenshots (`monotonic_now - frame_captured_at > max_frame_age`).
  - For `click`: requires exact latest frame (`action.frame_sequence == current_frame_sequence`), non-null integer non-boolean coordinates, valid positive screen dimensions, and strict bounds (`0 <= x < screen_width`, `0 <= y < screen_height`).
  - GUI clicking is intentionally **validated-only** today (not executed) until UI grounding/accessibility verification is added.

### Challenge 3: Instruction Changes Mid-Sentence / Mid-Inference
- **Problem:** If a user says *"open notepad"* and interrupts with *"open calculator"* while inference is running, the delayed result from the first instruction must not execute.
- **Solution:**
  - `InstructionManager` guards the active instruction and monotonic `instruction_version` with a `threading.RLock`.
  - `InferenceConsumer` captures `instruction_version` *before* calling `asyncio.to_thread(self.agent.analyze, ...)` and re-reads `current_instruction_version` *after* inference finishes.
  - `ActionValidator` rejects any `ActionRequest` where `action.instruction_version != current_instruction_version`.
  - `execute_validated()` refuses to invoke `subprocess.Popen` whenever `is_valid` is `False`.
  - Additionally, `last_executed_version` ensures a validated `open_app` instruction executes **once per version**, preventing repeated window launches on subsequent frames.

### Challenge 4: Continuous Awareness Without Burning Inference Credits
- **Zero-Cost Local Stack:** Synapse requires **no paid cloud APIs**:
  - Offline STT: **Vosk** (`vosk-model-small-en-us-0.15`).
  - Local VLM: **Ollama `moondream:latest`** (1.2 GB allocated on GPU, 100% GPU execution on an RTX 3050 4 GB Laptop GPU) with `MockVisionAgent` as a clearly labeled fallback when no vision model is installed.
- **Direct Command Bypass:** Deterministic allowlisted commands (`open calculator`, `open notepad`) bypass the vision model entirely and go straight through `CommandFilter -> InstructionManager -> ActionMapper -> ActionValidator -> ActionExecutor`, executing in **~1.5 ms mean latency** with zero GPU/token cost.
- **Image Resizing & Persistent Connections:** Frames sent to `OllamaVisionAgent` are downscaled to max dimension `384 px` (JPEG quality `70`, matching Moondream's native vision encoder input size), sent over a persistent HTTP keep-alive `requests.Session()` with `keep_alive="10m"` and `num_predict=40`, cutting real concurrent inference latency from `1.21 s` to **`0.637 s` avg (`0.706 s` P95, `0.692 s` frame age)**.
- **Future Optimization (Not Yet Implemented):** `app/perception/change_detector.py` is reserved for perceptual frame-diff gating so unchanged screens skip inference altogether.

---

## 3. Concurrency, Thread Safety, and Shutdown Design

| Component | Execution Context | Safety / Shutdown Mechanism |
|---|---|---|
| `ScreenObserver` | `asyncio` task + `asyncio.to_thread` per capture | `mss.mss()` created per worker call (thread-safe GDI handles on Windows); uses `stop_event.wait(timeout=interval)` for prompt shutdown; capture errors are counted and retried without crashing the loop. |
| `VoiceListener` | `asyncio.to_thread` blocking loop | Default system mic (`device=None`); polls `_stop_requested` every `0.1s` and calls `sd.stop()`. `capture_audio()` never clears a pending stop flag (explicit `reset()` provided) so stop requests cannot be lost. |
| `SpeechRecognizer` | `asyncio.to_thread` | Resolves Vosk model path relative to project root; returns `""` on empty audio; creates a fresh `KaldiRecognizer` per clip. |
| `InferenceConsumer` | `asyncio` task + `asyncio.to_thread` for VLM calls | Re-checks `instruction_version` post-inference; isolates inference and subprocess errors; tracks `latest_command_accepted`/`latest_command_message` separately from frame validation so rejected commands stay visible on the dashboard. |
| `Dashboard <-> Agent` | Separate processes | Atomic temp-file + `os.replace()` writes to `runtime/synapse_state.json`; dashboard sends validated commands and `{"stop": true}` through `runtime/synapse_command.json` (which avoids Windows venv-launcher PID termination issues). |

---

## 4. Security Boundaries

- **No arbitrary command execution:** Speech text is normalized and checked against a fixed `CommandFilter` allowlist (`open calculator`, `open notepad`, `describe what is visible on my screen`) plus safe phrasing aliases.
- **No shell execution:** `ActionExecutor` calls `subprocess.Popen(command)` on fixed argument lists (`["calc.exe"]`, `["notepad.exe"]`) — never `shell=True`.
- **Dashboard XSS protection:** All dynamic state strings rendered via `st.markdown(..., unsafe_allow_html=True)` are escaped with `html.escape()`.
- **Bounded HTTP calls:** `OllamaVisionAgent` posts only to local Ollama (`127.0.0.1:11434` by default) with explicit timeouts (`90.0s` default to accommodate cold model loads).
- **Privacy & repo hygiene:** `.gitignore` excludes `screenshots/`, `models/`, `runtime/`, `.env`, `.venv/`, and caches.

---

## 5. Module Responsibilities

| File | Responsibility |
|---|---|
| `app/perception/screen_capture.py` | Captures primary monitor via MSS as a Pillow RGB image. |
| `app/perception/screen_observer.py` | Continuous async observer with `maxsize=1` latest-frame-wins queue. |
| `app/audio/voice_listener.py` | Interruptible microphone recorder (`sounddevice`). |
| `app/audio/speech_recognizer.py` | Offline Vosk STT decoding. |
| `app/command/command_filter.py` | Normalization, aliases, and strict allowlist gate. |
| `app/command/action_mapper.py` | Maps canonical commands to structured action dicts. |
| `app/intelligence/instruction_manager.py` | Thread-safe instruction storage and monotonic versioning. |
| `app/intelligence/vision_agent.py` | `OllamaVisionAgent` (local `moondream`) and `MockVisionAgent` fallback. |
| `app/intelligence/inference_consumer.py` | End-to-end orchestration, stale checks, one-shot guard, telemetry snapshots. |
| `app/intelligence/metrics.py` | Average inference, queue delay, frame age, P95 latency, throughput. |
| `app/execution/action_validator.py` | Enforces freshness, version consistency, bounds, types, allowlist. |
| `app/execution/action_executor.py` | Safe allowlisted Windows application launcher with error handling. |
| `app/main.py` | CLI entry point, graceful shutdown, state writer, command inbox poller. |
| `dashboard/app.py` | Dark-theme Streamlit telemetry dashboard and Start/Stop/Command controls. |

---

## 6. Known Limitations & Planned Evolution

1. **Small-VLM Prompt Sensitivity:** `moondream:latest` runs fast on 4 GB VRAM (`100% GPU`, ~0.75–1.15 s warm) but can occasionally misread dense UI text compared to larger VLMs and benefits from short, direct prompts rather than verbose system-prompt wrappers.
2. **Cold Model Load:** First request after idle takes ~65s on this laptop GPU while Ollama loads weights into VRAM; keeping the model warm (or sending a startup warmup ping) eliminates cold-start latency during demos.
3. **No Frame-Change Gating Yet:** Every interval still captures and queues frames even when the screen is static (`change_detector.py` is reserved for this).
4. **Polling vs. WebRTC/Streaming STT:** Audio is captured in fixed 5s chunks via `sounddevice`; streaming partial Vosk recognition or WebRTC would further reduce voice-to-action latency.
5. **Single Inference Worker:** Throughput is bounded by one local GPU inference call at a time; safe OS execution currently targets Windows (`calc.exe`, `notepad.exe`).
