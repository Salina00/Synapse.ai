
# Synapse

**See. Listen. Understand. Act.**

Synapse is a computer-use AI agent currently under development. It aims to observe the user's screen, understand instructions, and eventually perform relevant actions through a modular, asynchronous architecture.

The project focuses on building a responsive system that separates screen observation, AI inference, and action handling while exploring challenges such as concurrency, latency, frame dropping, and stale actions.

## Current Features

- **Screen Capture:** Captures screenshots using MSS and Pillow.
- **Asynchronous Screen Observation:** Continuously captures screen frames without blocking the main event loop.
- **Latest Frame Processing:** Uses a bounded asynchronous queue to prioritize recent screenshots and prevent unnecessary backlog.
- **Mock Vision Agent:** Simulates AI inference with a configurable processing delay.
- **Concurrent Processing:** Runs screen observation and inference as separate asynchronous tasks.
- **Performance Metrics:** Tracks inference time, queue delay, frame age, and dropped frames.
- **Benchmarking:** Includes sequential and concurrent benchmark implementations to study differences in processing behavior.

## Architecture

Synapse is designed around three main components:

| Component | Responsibility |
|---|---|
| Perception | Captures and observes the screen. |
| Intelligence | Processes incoming frames and interprets instructions. |
| Execution | Validates proposed actions before they can be handled. |

### Current Processing Flow

```text
         Screen
            |
            v
     Screen Capture
            |
            v
     Screen Observer
            |
            v
   Async Frame Queue
            |
            v
    Inference Consumer
            |
            v
     Mock Vision Agent
            |
            v
   Performance Metrics
```

The execution layer is being developed separately and will introduce safeguards against outdated screenshots, changed instructions, and invalid coordinates.

## Tech Stack

- **Language:** Python
- **Asynchronous Processing:** asyncio
- **Screen Capture:** MSS
- **Image Processing:** Pillow
- **Data Structures:** Python Dataclasses
- **Testing:** pytest

## Project Structure

```text
Computer-Agent/
│
├── app/
│   ├── perception/
│   │   ├── screen_capture.py
│   │   └── screen_observer.py
│   │
│   ├── intelligence/
│   │   ├── vision_agent.py
│   │   ├── intent_consumer.py
│   │   └── metrics.py
│   │
│   ├── execution/
│   │   ├── __init__.py
│   │   └── action_validator.py
│   │
│   └── main.py
│
├── benchmarks/
│   ├── sequential_baseline.py
│   └── concurrent_benchmark.py
│
├── requirements.txt
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 or later
- Git

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
cd YOUR_REPOSITORY
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run Synapse

```bash
python -m app.main
```

### 5. Run the benchmarks

Sequential benchmark:

```bash
python -m benchmarks.sequential_baseline
```

Concurrent benchmark:

```bash
python -m benchmarks.concurrent_benchmark
```

## Benchmarking

The project currently includes two processing approaches:

**Sequential Processing**

Screen capture and inference happen one after another. The next frame is captured only after the current inference finishes.

**Concurrent Processing**

Screen observation and inference run independently. While inference is processing a frame, screen observation can continue capturing newer frames.

A bounded queue with a capacity of one ensures that pending frames are replaced with newer ones when the consumer cannot keep up.

This approach prioritizes recent screen information instead of processing an increasingly outdated backlog.

### Initial Benchmark Results

The following results were observed during an initial local experiment using a simulated inference delay of approximately two seconds.

| Metric | Sequential | Concurrent |
|---|---:|---:|
| Execution time | 8.37 s | 8.26 s |
| Frames processed | 4 | 4 |
| Frames captured | 4 | 41 |
| Processing throughput | 0.48 FPS | 0.48 FPS |

The concurrent experiment also recorded 36 dropped frames.

These results are from an initial local run and are intended to demonstrate the difference between sequential and concurrent observation. They are not a final performance evaluation.

**Note:** The current vision agent uses simulated inference. It does not perform actual visual understanding yet.

## Development Roadmap

- [x] Project setup and dependency configuration
- [x] Screen capture implementation
- [x] Asynchronous screen observer
- [x] Bounded frame queue and frame dropping
- [x] Mock vision agent
- [x] Concurrent inference consumer
- [x] Performance metrics
- [x] Sequential benchmark
- [x] Concurrent benchmark
- [ ] Action validation and stale-frame handling
- [ ] Instruction versioning and interruption handling
- [ ] Voice input integration
- [ ] Local vision model integration
- [ ] Safe action execution
- [ ] End-to-end testing and performance evaluation

## Current Status

Synapse is an early-stage engineering project. The current implementation establishes the foundation for asynchronous screen observation, simulated inference, and performance measurement.

The next development phase focuses on action validation and building a reliable connection between perception, intelligence, and execution.

## Contributing

This project is currently being developed as an individual engineering project. Suggestions, feedback, and discussions are welcome.

## License

To be added.
