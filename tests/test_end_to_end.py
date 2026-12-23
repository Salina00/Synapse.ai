import asyncio
import time
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from app.intelligence.inference_consumer import InferenceConsumer
from app.intelligence.metrics import MetricsCalculator
from app.intelligence.vision_agent import (
    MockVisionAgent,
    OllamaVisionAgent,
    create_vision_agent,
)
from app.perception.screen_observer import ScreenFrame, ScreenObserver


class DummyObserver:
    def __init__(self, sequence: int = 1) -> None:
        self.sequence = sequence
        self.dropped_frames = 0


def make_frame(sequence: int = 1, age: float = 0.0) -> ScreenFrame:
    return ScreenFrame(
        image=Image.new("RGB", (1920, 1080), color=(0, 0, 0)),
        captured_at=time.monotonic() - age,
        sequence=sequence,
    )


@pytest.mark.asyncio
async def test_default_describe_instruction_works_end_to_end():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        outcome = await consumer.process_frame(make_frame(sequence=1))

    assert outcome["valid"] is True
    assert outcome["status"] == "described"
    assert outcome["executed"] is False
    assert consumer.processed_frames == 1
    assert consumer.latest_response is not None
    assert consumer.latest_response["is_mock"] is True
    mock_popen.assert_not_called()


@pytest.mark.asyncio
async def test_open_calculator_executes_once_via_full_pipeline():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))

    version = consumer.submit_voice_command("Open the Calculator.")
    assert version == 2

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        first = await consumer.process_frame(make_frame(sequence=1))
        observer.sequence = 2
        second = await consumer.process_frame(make_frame(sequence=2))

    assert first["valid"] is True
    assert first["executed"] is True
    assert first["status"] == "executed"
    assert second["status"] == "already_executed"
    mock_popen.assert_called_once_with(["calc.exe"])


@pytest.mark.asyncio
async def test_open_notepad_executes_once_via_full_pipeline():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))

    consumer.submit_voice_command("open notepad")

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        outcome = await consumer.process_frame(make_frame(sequence=1))

    assert outcome["valid"] is True
    assert outcome["executed"] is True
    mock_popen.assert_called_once_with(["notepad.exe"])


@pytest.mark.asyncio
async def test_unsupported_command_never_reaches_execution():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))

    # Even if forced past CommandFilter directly into InstructionManager
    consumer.update_user_instruction("open powershell and delete files")

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        outcome = await consumer.process_frame(make_frame(sequence=1))

    assert outcome["status"] == "invalid_command"
    assert outcome["executed"] is False
    mock_popen.assert_not_called()

    # And via submit_voice_command it is blocked before updating InstructionManager
    current_before = consumer.instruction_manager.get_current_instruction()
    assert consumer.submit_voice_command("format drive c") is None
    assert consumer.instruction_manager.get_current_instruction() == current_before


@pytest.mark.asyncio
async def test_outdated_screenshot_blocks_execution():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(
        observer=observer,
        agent=MockVisionAgent(delay=0.0),
        max_frame_age=0.5,
    )
    consumer.submit_voice_command("open calculator")

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        outcome = await consumer.process_frame(make_frame(sequence=1, age=2.0))

    assert outcome["valid"] is False
    assert outcome["validation_message"] == "Screenshot is too old."
    assert outcome["executed"] is False
    mock_popen.assert_not_called()


@pytest.mark.asyncio
async def test_instruction_change_during_inference_blocks_stale_result():
    observer = DummyObserver(sequence=1)

    class ChangingInstructionAgent:
        backend_name = "fake"
        model_name = "fake"
        is_mock = True

        def __init__(self, target_consumer: InferenceConsumer) -> None:
            self.target_consumer = target_consumer

        def analyze(self, image, instruction):
            # Simulate user changing instruction while inference runs
            self.target_consumer.update_user_instruction("open calculator")
            return {
                "response": {"decision": "stale"},
                "inference_time": 0.01,
            }

    consumer = InferenceConsumer(observer=observer)
    consumer.agent = ChangingInstructionAgent(consumer)

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        outcome = await consumer.process_frame(make_frame(sequence=1))

    assert outcome["valid"] is False
    assert outcome["validation_message"] == "Instruction has changed."
    assert outcome["executed"] is False
    mock_popen.assert_not_called()


@pytest.mark.asyncio
async def test_executor_failure_does_not_crash_consumer():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))
    consumer.submit_voice_command("open calculator")

    with patch(
        "app.execution.action_executor.subprocess.Popen",
        side_effect=OSError("launch failed"),
    ):
        outcome = await consumer.process_frame(make_frame(sequence=1))

    assert outcome["valid"] is True
    assert outcome["executed"] is False
    assert outcome["status"] == "failed"
    assert consumer.failed_executions == 1
    assert consumer.processed_frames == 1


@pytest.mark.asyncio
async def test_screen_observer_latest_frame_wins_and_drops_old():
    class FastFakeCapture:
        def __init__(self) -> None:
            self.count = 0

        def capture(self) -> Image.Image:
            self.count += 1
            return Image.new("RGB", (64, 64), color=(self.count, 0, 0))

    observer = ScreenObserver(interval=0.01, capture=FastFakeCapture())
    stop_event = asyncio.Event()
    task = asyncio.create_task(observer.run(stop_event))

    await asyncio.sleep(0.12)
    stop_event.set()
    await task

    assert observer.sequence >= 3
    assert observer.dropped_frames >= 1
    latest = await observer.get_latest_frame()
    assert latest.sequence == observer.sequence


def test_metrics_calculator_empty_and_values():
    empty = MetricsCalculator([])
    assert empty.average("inference_time") == 0.0
    assert empty.percentile("inference_time", 95) == 0.0
    assert empty.throughput(10.0) == 0.0

    calc = MetricsCalculator([
        {"inference_time": 0.1, "queue_delay": 0.01, "frame_age": 0.11},
        {"inference_time": 0.2, "queue_delay": 0.02, "frame_age": 0.22},
        {"inference_time": 1.0, "queue_delay": 0.03, "frame_age": 1.03},
    ])
    report = calc.generate_report(total_time=2.0)
    assert report["average_inference"] == pytest.approx(1.3 / 3)
    assert report["average_queue_delay"] == pytest.approx(0.02)
    assert report["p95_inference"] == pytest.approx(1.0)
    assert report["throughput_fps"] == pytest.approx(1.5)


def test_create_vision_agent_auto_falls_back_to_mock():
    with patch.object(OllamaVisionAgent, "find_installed_vision_model", return_value=None):
        agent, status = create_vision_agent(backend="auto", delay=0.0)

    assert isinstance(agent, MockVisionAgent)
    assert agent.is_mock is True
    assert "no visual understanding" in status.lower()


def test_ollama_vision_agent_analyze_mocked_http():
    fake_resp = MagicMock()
    fake_resp.json.return_value = {"response": "A code editor window is visible."}
    fake_resp.raise_for_status.return_value = None

    with patch("app.intelligence.vision_agent.requests.Session.post", return_value=fake_resp) as mock_post:
        agent = OllamaVisionAgent(model="moondream", host="http://127.0.0.1:11434")
        result = agent.analyze(Image.new("RGB", (1280, 720)), "describe my screen")

    assert result["is_mock"] is False
    assert result["backend"] == "ollama"
    assert result["model"] == "moondream"
    assert result["response"]["decision"] == "A code editor window is visible."
    mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_rejected_command_persists_across_subsequent_frames():
    observer = DummyObserver(sequence=1)
    consumer = InferenceConsumer(observer=observer, agent=MockVisionAgent(delay=0.0))

    assert consumer.submit_voice_command("delete everything") is None
    assert consumer.latest_command_accepted is False
    assert consumer.latest_command_message == "Command not supported."

    # Normal describe frame runs afterwards and must NOT overwrite command rejection status
    outcome = await consumer.process_frame(make_frame(sequence=1))
    assert outcome["status"] == "described"

    snapshot = consumer.get_status_snapshot()
    assert snapshot["latest_recognized_command"] == "delete everything"
    assert snapshot["latest_command_accepted"] is False
    assert snapshot["latest_command_message"] == "Command not supported."
    assert snapshot["execution_status"] == "described"
    assert snapshot["validation_valid"] is True


def test_sequential_benchmark_queue_delay_excludes_capture_time():
    from benchmarks.sequential_baseline import run_sequential_benchmark

    class SlowCapture:
        def capture(self) -> Image.Image:
            time.sleep(0.05)
            return Image.new("RGB", (64, 64), color=(0, 0, 0))

    summary = run_sequential_benchmark(
        duration=0.05,
        capture_override=SlowCapture(),
        agent_override=MockVisionAgent(delay=0.01),
    )

    assert summary["frames_processed"] >= 1
    # queue_delay measures only post-capture wait before inference, NOT the 0.05s capture
    assert summary["average_queue_delay"] < 0.01


def test_dashboard_escapes_html_in_state_strings(tmp_path):
    import json
    from streamlit.testing.v1 import AppTest

    state_file = tmp_path / "synapse_state.json"
    state_file.write_text(
        json.dumps({
            "running": False,
            "updated_at": time.time(),
            "agent_is_mock": True,
            "agent_backend": "<script>b</script>",
            "agent_model": "<b>m</b>",
            "current_instruction": "describe what is visible on my screen",
            "instruction_version": 1,
            "latest_recognized_command": "<img src=x onerror=alert(1)>",
            "latest_command_accepted": False,
            "latest_command_message": "Command not supported.",
            "validation_valid": True,
            "validation_message": "Action passed validation.",
            "execution_status": "described",
            "execution_message": "Screen description completed.",
            "frames_captured": 1,
            "frames_processed": 1,
            "frames_dropped": 0,
            "throughput_fps": 1.0,
            "average_inference": 0.1,
            "average_queue_delay": 0.01,
            "average_frame_age": 0.11,
            "p95_inference": 0.1,
        }),
        encoding="utf-8",
    )

    from pathlib import Path
    project_root = Path(__file__).resolve().parents[1]
    wrapper = tmp_path / "run_dash.py"
    wrapper.write_text(
        (
            "import sys\n"
            "from pathlib import Path\n"
            f"sys.path.insert(0, r'{project_root}')\n"
            "import dashboard.app as dash_mod\n"
            f"dash_mod.STATE_FILE = Path(r'{state_file}')\n"
            "dash_mod.main()\n"
        ),
        encoding="utf-8",
    )

    at = AppTest.from_file(str(wrapper)).run(timeout=20)

    assert len(at.exception) == 0
    rendered = "\n".join(m.value for m in at.markdown)
    assert "<img src=x onerror=alert(1)>" not in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered
    assert "<script>b</script>" not in rendered
    assert "&lt;script&gt;b&lt;/script&gt;" in rendered

