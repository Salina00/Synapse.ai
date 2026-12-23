import argparse
import asyncio
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.audio.speech_recognizer import SpeechRecognizer
from app.audio.voice_listener import VoiceListener
from app.intelligence.inference_consumer import InferenceConsumer
from app.intelligence.metrics import MetricsCalculator
from app.intelligence.vision_agent import create_vision_agent
from app.perception.screen_observer import ScreenObserver


DEFAULT_STATE_FILE = Path("runtime/synapse_state.json")
DEFAULT_COMMAND_FILE = Path("runtime/synapse_command.json")


def _write_state_atomic(state_path: Path, payload: Dict[str, Any]) -> None:
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = state_path.with_suffix(state_path.suffix + ".tmp")
        tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp_path, state_path)
    except Exception:
        pass


def build_runtime_state(
    running: bool,
    start_monotonic: float,
    observer: ScreenObserver,
    consumer: InferenceConsumer,
    backend_status: str,
    voice_status: str,
) -> Dict[str, Any]:
    elapsed = max(0.0, time.monotonic() - start_monotonic)
    calculator = MetricsCalculator(consumer.metrics)
    report = calculator.generate_report(total_time=elapsed)
    snapshot = consumer.get_status_snapshot()
    snapshot.update({
        "running": running,
        "pid": os.getpid(),
        "updated_at": time.time(),
        "elapsed_seconds": elapsed,
        "frames_captured": observer.sequence,
        "frames_processed": consumer.processed_frames,
        "frames_dropped": observer.dropped_frames,
        "capture_errors": observer.capture_errors,
        "throughput_fps": report.get("throughput_fps", 0.0),
        "average_inference": report.get("average_inference", 0.0),
        "average_queue_delay": report.get("average_queue_delay", 0.0),
        "average_frame_age": report.get("average_frame_age", 0.0),
        "p95_inference": report.get("p95_inference", 0.0),
        "backend_status": backend_status,
        "voice_status": voice_status,
        "recent_metrics": list(consumer.metrics[-40:]),
    })
    return snapshot


async def run_synapse(
    duration: Optional[float] = 20.0,
    backend: str = "auto",
    model: Optional[str] = None,
    inference_delay: float = 2.0,
    interval: float = 0.1,
    max_frame_age: float = 3.0,
    enable_voice: bool = True,
    mic_device: Optional[int] = None,
    state_file: Optional[Path] = DEFAULT_STATE_FILE,
    command_file: Optional[Path] = DEFAULT_COMMAND_FILE,
) -> Dict[str, Any]:
    # 1. Initialize vision agent backend (real local Ollama VLM if available, else explicit mock fallback)
    agent, backend_status = create_vision_agent(
        backend=backend,
        model=model,
        delay=inference_delay,
    )
    print(f"\n[Vision] {backend_status}")

    # 2. Initialize screen observer & inference consumer
    observer = ScreenObserver(interval=interval)
    start_time = time.monotonic()
    voice_status = "disabled"

    def publish_state(running: bool = True) -> None:
        if state_file is None:
            return
        payload = build_runtime_state(
            running=running,
            start_monotonic=start_time,
            observer=observer,
            consumer=consumer,
            backend_status=backend_status,
            voice_status=voice_status,
        )
        _write_state_atomic(state_file, payload)

    consumer = InferenceConsumer(
        observer=observer,
        agent=agent,
        max_frame_age=max_frame_age,
        on_state_change=lambda _snap: publish_state(running=True),
    )

    # 3. Initialize optional voice components gracefully
    voice_listener: Optional[VoiceListener] = None
    speech_recognizer: Optional[SpeechRecognizer] = None
    if enable_voice:
        try:
            voice_listener = VoiceListener(duration=5, device=mic_device)
            speech_recognizer = SpeechRecognizer()
            voice_status = "ready"
        except Exception as exc:
            voice_status = f"unavailable: {exc}"
            voice_listener = None
            speech_recognizer = None
            print(f"[Voice] Unavailable ({exc}). Continuing without voice input.")

    # 4. Shared shutdown signal
    stop_event = asyncio.Event()

    async def listen_for_instruction() -> None:
        nonlocal voice_status
        if voice_listener is None or speech_recognizer is None:
            return

        print("\nVoice input is ready!")
        voice_status = "listening"
        publish_state(running=True)

        try:
            while not stop_event.is_set():
                try:
                    audio = await asyncio.to_thread(voice_listener.capture_audio)
                except Exception as exc:
                    voice_status = f"error: {exc}"
                    print(f"[Voice] Microphone capture error: {exc}")
                    publish_state(running=True)
                    break

                if stop_event.is_set() or len(audio) == 0:
                    break

                try:
                    text = await asyncio.to_thread(speech_recognizer.recognize, audio)
                except Exception as exc:
                    print(f"[Voice] Recognition error: {exc}")
                    continue

                if text.strip():
                    print("\nRecognized speech:", text)
                    consumer.submit_voice_command(text)
                else:
                    print("No speech recognized.")
        except asyncio.CancelledError:
            pass

    async def poll_external_commands() -> None:
        if command_file is None:
            return
        try:
            while not stop_event.is_set():
                if command_file.exists():
                    try:
                        raw = command_file.read_text(encoding="utf-8")
                        command_file.unlink(missing_ok=True)
                        data = json.loads(raw)
                        if isinstance(data, dict):
                            if data.get("stop") is True:
                                print("\nStop command received.")
                                stop_event.set()
                                if voice_listener is not None:
                                    voice_listener.stop()
                                break
                            cmd = data.get("command")
                            if isinstance(cmd, str):
                                # Route through the exact same CommandFilter allowlist
                                consumer.submit_voice_command(cmd)
                    except Exception as exc:
                        print(f"[Command Inbox] Failed to process command file: {exc}")
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=0.25)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            pass

    async def publish_heartbeat() -> None:
        if state_file is None:
            return
        try:
            while not stop_event.is_set():
                publish_state(running=True)
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=0.5)
                except asyncio.TimeoutError:
                    pass
        except asyncio.CancelledError:
            pass

    # Clear any stale command file from a previous session
    if command_file is not None and command_file.exists():
        try:
            command_file.unlink()
        except OSError:
            pass

    # 5. Start independent concurrent tasks
    observer_task = asyncio.create_task(observer.run(stop_event))
    consumer_task = asyncio.create_task(consumer.run(stop_event))
    tasks = [observer_task, consumer_task]

    if voice_listener is not None and speech_recognizer is not None:
        tasks.append(asyncio.create_task(listen_for_instruction()))
    if command_file is not None:
        tasks.append(asyncio.create_task(poll_external_commands()))
    if state_file is not None:
        tasks.append(asyncio.create_task(publish_heartbeat()))

    print("\nSynapse is running...")
    publish_state(running=True)

    try:
        if duration is not None and duration > 0:
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=duration)
            except asyncio.TimeoutError:
                pass
        else:
            await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("\nInterrupted by user.")
    finally:
        print("\nStopping Synapse...")
        stop_event.set()
        if voice_listener is not None:
            voice_listener.stop()
        await asyncio.gather(*tasks, return_exceptions=True)
        publish_state(running=False)

    # 6. Final statistics and report
    total_time = max(0.0, time.monotonic() - start_time)
    calculator = MetricsCalculator(consumer.metrics)
    report = calculator.generate_report(total_time=total_time)

    print("\n--- Synapse Statistics ---")
    print(f"Backend: {agent.backend_name} ({agent.model_name})")
    print(f"Frames captured: {observer.sequence}")
    print(f"Frames processed: {consumer.processed_frames}")
    print(f"Frames dropped: {observer.dropped_frames}")
    print(f"Executed actions: {consumer.executed_actions}")
    print(f"Rejected actions: {consumer.rejected_actions}")
    print(f"Total time: {total_time:.2f} seconds")
    print(f"Processing throughput: {report.get('throughput_fps', 0.0):.2f} frames/second")

    print("\n--- Performance Report ---")
    print(f"Average inference: {report['average_inference']:.4f} seconds")
    print(f"Average queue delay: {report['average_queue_delay']:.4f} seconds")
    print(f"Average frame age: {report['average_frame_age']:.4f} seconds")
    print(f"P95 inference latency: {report['p95_inference']:.4f} seconds")

    return build_runtime_state(
        running=False,
        start_monotonic=start_time,
        observer=observer,
        consumer=consumer,
        backend_status=backend_status,
        voice_status=voice_status,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Synapse AI Computer-Use Agent")
    parser.add_argument(
        "--duration",
        type=float,
        default=20.0,
        help="Run duration in seconds (0 to run until stopped).",
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "mock", "ollama"],
        default="auto",
        help="Vision agent backend (default: auto).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Ollama vision model name (e.g. moondream).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Simulated delay in seconds for MockVisionAgent.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.1,
        help="Screen capture interval in seconds.",
    )
    parser.add_argument(
        "--max-frame-age",
        type=float,
        default=3.0,
        help="Maximum allowed screenshot age in seconds.",
    )
    parser.add_argument(
        "--no-voice",
        action="store_true",
        help="Disable microphone voice input.",
    )
    parser.add_argument(
        "--mic-device",
        type=int,
        default=None,
        help="Optional sounddevice input device index.",
    )
    parser.add_argument(
        "--state-file",
        type=str,
        default=str(DEFAULT_STATE_FILE),
        help="Path to JSON file for live dashboard state.",
    )
    parser.add_argument(
        "--command-file",
        type=str,
        default=str(DEFAULT_COMMAND_FILE),
        help="Path to JSON inbox file for validated external commands.",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    duration = args.duration if args.duration > 0 else None
    await run_synapse(
        duration=duration,
        backend=args.backend,
        model=args.model,
        inference_delay=args.delay,
        interval=args.interval,
        max_frame_age=args.max_frame_age,
        enable_voice=not args.no_voice,
        mic_device=args.mic_device,
        state_file=Path(args.state_file) if args.state_file else None,
        command_file=Path(args.command_file) if args.command_file else None,
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

