import asyncio
import time
from typing import Any, Callable, Dict, List, Optional

from app.command.action_mapper import ActionMapper
from app.command.command_filter import CommandFilter
from app.execution.action_executor import ActionExecutor
from app.execution.action_validator import ActionRequest, ActionValidator
from app.intelligence.instruction_manager import InstructionManager
from app.intelligence.vision_agent import MockVisionAgent


DEFAULT_INSTRUCTION = "describe what is visible on my screen"


class InferenceConsumer:
    def __init__(
        self,
        observer: Any,
        agent: Optional[Any] = None,
        max_frame_age: float = 3.0,
        validator: Optional[ActionValidator] = None,
        executor: Optional[ActionExecutor] = None,
        action_mapper: Optional[ActionMapper] = None,
        command_filter: Optional[CommandFilter] = None,
        instruction_manager: Optional[InstructionManager] = None,
        on_state_change: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.observer = observer
        self.agent = agent if agent is not None else MockVisionAgent()
        self.validator = (
            validator if validator is not None else ActionValidator(max_frame_age=max_frame_age)
        )
        self.action_mapper = action_mapper if action_mapper is not None else ActionMapper()
        self.command_filter = command_filter if command_filter is not None else CommandFilter()
        self.executor = executor if executor is not None else ActionExecutor()
        self.instruction_manager = (
            instruction_manager if instruction_manager is not None else InstructionManager()
        )
        self.instruction_manager.update_instruction(DEFAULT_INSTRUCTION)
        self.on_state_change = on_state_change

        self.processed_frames: int = 0
        self.rejected_actions: int = 0
        self.executed_actions: int = 0
        self.failed_executions: int = 0
        self.metrics: List[Dict[str, float]] = []
        self.events: List[Dict[str, Any]] = []
        self.last_executed_version: Optional[int] = None

        self.latest_recognized_command: Optional[str] = None
        self.latest_command_accepted: Optional[bool] = None
        self.latest_command_message: str = "No command received yet."
        self.latest_action: Optional[Dict[str, Any]] = None
        self.latest_validation_valid: Optional[bool] = None
        self.latest_validation_message: str = "Waiting for first frame."
        self.latest_execution_status: str = "idle"
        self.latest_execution_message: str = "No action executed yet."
        self.latest_response: Optional[Dict[str, Any]] = None

    def _record_event(self, event_type: str, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        entry: Dict[str, Any] = {
            "timestamp": time.strftime("%H:%M:%S"),
            "type": event_type,
            "message": message,
        }
        if details:
            entry["details"] = details
        self.events.append(entry)
        if len(self.events) > 50:
            self.events = self.events[-50:]

    def _notify_state(self) -> None:
        if self.on_state_change is not None:
            try:
                self.on_state_change(self.get_status_snapshot())
            except Exception:
                pass

    def get_status_snapshot(self) -> Dict[str, Any]:
        instruction, version = self.instruction_manager.get_current_instruction()
        return {
            "current_instruction": instruction,
            "instruction_version": version,
            "latest_recognized_command": self.latest_recognized_command,
            "latest_command_accepted": self.latest_command_accepted,
            "latest_command_message": self.latest_command_message,
            "latest_action": self.latest_action,
            "validation_valid": self.latest_validation_valid,
            "validation_message": self.latest_validation_message,
            "execution_status": self.latest_execution_status,
            "execution_message": self.latest_execution_message,
            "latest_response": self.latest_response,
            "processed_frames": self.processed_frames,
            "rejected_actions": self.rejected_actions,
            "executed_actions": self.executed_actions,
            "failed_executions": self.failed_executions,
            "agent_backend": getattr(self.agent, "backend_name", type(self.agent).__name__),
            "agent_model": getattr(self.agent, "model_name", "unknown"),
            "agent_is_mock": bool(getattr(self.agent, "is_mock", False)),
            "events": list(self.events[-20:]),
        }

    def update_user_instruction(self, new_instruction: str) -> int:
        version = self.instruction_manager.update_instruction(new_instruction)
        self.latest_recognized_command = new_instruction
        self.latest_command_accepted = True
        self.latest_command_message = f"Instruction accepted (v{version})."
        self._record_event(
            "instruction",
            f"Updated instruction to '{new_instruction}' (v{version}).",
        )

        print(f"\nNew instruction: {new_instruction}")
        print(f"Instruction version: {version}")
        self._notify_state()
        return version

    def submit_voice_command(self, recognized_text: str) -> Optional[int]:
        """Filter raw speech text and update instruction only if allowlisted."""
        is_valid, result = self.command_filter.filter_command(recognized_text)
        self.latest_recognized_command = recognized_text
        self.latest_command_accepted = is_valid

        if is_valid:
            print(f"\nAccepted command: {result}")
            version = self.update_user_instruction(result)
            self.latest_command_message = f"Mapped to '{result}' (v{version})."
            self._notify_state()
            return version

        # Keep command rejection separate from per-frame action validation so
        # subsequent describe frames cannot overwrite the rejected command result.
        self.latest_command_message = result
        self._record_event(
            "command_rejected",
            f"Ignored speech '{recognized_text}': {result}",
        )
        print(f"\nIgnored speech: {result}")
        self._notify_state()
        return None

    async def process_frame(self, frame: Any) -> Dict[str, Any]:
        """Process a single captured frame through mapping, inference, validation, and execution."""
        processing_started = time.monotonic()
        queue_delay = max(0.0, processing_started - frame.captured_at)

        print(f"\nProcessing Frame: {frame.sequence}")

        instruction, instruction_version = self.instruction_manager.get_current_instruction()
        mapped_action = self.action_mapper.map_command(instruction)

        if mapped_action is None:
            self.rejected_actions += 1
            self.latest_action = None
            self.latest_validation_valid = False
            self.latest_validation_message = "No valid action mapping found."
            self.latest_execution_status = "blocked"
            self.latest_execution_message = "Invalid command never reached execution."
            self._record_event(
                "mapping_rejected",
                f"No valid action mapping for instruction '{instruction}'.",
            )
            print("No valid action mapping found.")
            self._notify_state()
            return {"status": "invalid_command", "executed": False}

        action_type = mapped_action["action_type"]
        application = mapped_action.get("application")

        # Prevent repeatedly launching the same app on every subsequent frame
        if action_type == "open_app" and self.last_executed_version == instruction_version:
            return {"status": "already_executed", "executed": False}

        # Run blocking AI inference in a worker thread for describe actions
        # (and optional non-mock reasoning); keep direct allowlisted app launches snappy.
        result: Optional[Dict[str, Any]] = None
        if action_type == "describe":
            try:
                result = await asyncio.to_thread(
                    self.agent.analyze,
                    frame.image,
                    instruction or DEFAULT_INSTRUCTION,
                )
            except Exception as exc:
                self._record_event("inference_error", f"Inference failed: {exc}")
                self.latest_execution_status = "error"
                self.latest_execution_message = f"Inference error: {exc}"
                print(f"Inference error: {exc}")
                self._notify_state()
                return {"status": "inference_error", "executed": False, "error": str(exc)}
            inference_time = float(result.get("inference_time", 0.0))
        else:
            inference_time = 0.0

        _, current_instruction_version = self.instruction_manager.get_current_instruction()

        action = ActionRequest(
            action_type=action_type,
            frame_sequence=frame.sequence,
            frame_captured_at=frame.captured_at,
            instruction_version=instruction_version,
            application=application,
        )
        self.latest_action = {
            "action_type": action.action_type,
            "application": action.application,
            "frame_sequence": action.frame_sequence,
            "instruction_version": action.instruction_version,
        }

        is_valid, validation_message = self.validator.validate(
            action=action,
            current_frame_sequence=self.observer.sequence,
            current_instruction_version=current_instruction_version,
            screen_width=frame.image.width,
            screen_height=frame.image.height,
        )
        self.latest_validation_valid = is_valid
        self.latest_validation_message = validation_message

        executed = False
        execution_message = ""
        if is_valid:
            print(f"Action accepted: {validation_message}")
            print("Validated action:", mapped_action)

            if action.action_type == "open_app":
                success, execution_message = self.executor.execute_validated(
                    action,
                    is_valid=is_valid,
                    validation_message=validation_message,
                )
                # Mark version handled so subsequent frames do not spam-launch the app
                self.last_executed_version = instruction_version
                if success:
                    executed = True
                    self.executed_actions += 1
                    self.latest_execution_status = "executed"
                    self._record_event("executed", execution_message)
                    print("Execution successful:", execution_message)
                else:
                    self.failed_executions += 1
                    self.latest_execution_status = "failed"
                    self._record_event("execution_failed", execution_message)
                    print("Execution failed:", execution_message)
                self.latest_execution_message = execution_message
            elif action.action_type == "describe":
                self.latest_execution_status = "described"
                execution_message = "Screen description completed (no OS action executed)."
                self.latest_execution_message = execution_message
                self._record_event("described", f"Frame {frame.sequence} analyzed.")
        else:
            self.rejected_actions += 1
            self.latest_execution_status = "rejected"
            execution_message = f"Validation rejected: {validation_message}"
            self.latest_execution_message = execution_message
            self._record_event("validation_rejected", execution_message)
            print(f"Action rejected: {validation_message}")

        self.processed_frames += 1
        frame_age = max(0.0, time.monotonic() - frame.captured_at)

        measurements = {
            "frame": float(frame.sequence),
            "queue_delay": queue_delay,
            "inference_time": inference_time,
            "frame_age": frame_age,
        }
        self.metrics.append(measurements)

        if result is not None:
            self.latest_response = result.get("response")
            print("AI Response:")
            print(result.get("response"))

        print(f"Queue delay: {queue_delay:.4f} seconds")
        print(f"Inference time: {inference_time:.4f} seconds")
        print(f"Frame age: {frame_age:.4f} seconds")
        print(f"Processed frames: {self.processed_frames}")

        self._notify_state()
        return {
            "status": self.latest_execution_status,
            "valid": is_valid,
            "validation_message": validation_message,
            "executed": executed,
            "execution_message": execution_message,
            "metrics": measurements,
        }

    async def run(self, stop_event: asyncio.Event) -> None:
        try:
            while not stop_event.is_set():
                try:
                    frame = await asyncio.wait_for(
                        self.observer.get_latest_frame(),
                        timeout=0.2,
                    )
                except asyncio.TimeoutError:
                    continue

                if stop_event.is_set():
                    break

                await self.process_frame(frame)
        except asyncio.CancelledError:
            pass

