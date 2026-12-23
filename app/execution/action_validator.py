from dataclasses import dataclass
from typing import Optional, Tuple
import time


ALLOWED_APPLICATIONS = frozenset({
    "calculator",
    "notepad",
})


@dataclass
class ActionRequest:
    action_type: str
    frame_sequence: int
    frame_captured_at: float
    instruction_version: int
    x: Optional[int] = None
    y: Optional[int] = None
    application: Optional[str] = None


class ActionValidator:

    def __init__(self, max_frame_age: float = 1.0) -> None:
        self.max_frame_age = max_frame_age
        self.allowed_applications = ALLOWED_APPLICATIONS

    def validate(
        self,
        action: Optional[ActionRequest],
        current_frame_sequence: int,
        current_instruction_version: int,
        screen_width: int,
        screen_height: int
    ) -> Tuple[bool, str]:
        if action is None:
            return False, "Action request is missing."

        # Check 1: Reject actions referring to future frames
        if action.frame_sequence > current_frame_sequence:
            return False, "Action references a future frame."

        # Check 2: Check screenshot age
        frame_age = time.monotonic() - action.frame_captured_at

        if frame_age > self.max_frame_age:
            return False, "Screenshot is too old."

        # Check 3: Check whether the instruction changed
        if action.instruction_version != current_instruction_version:
            return False, "Instruction has changed."

        # Check 4: Validate click actions strictly
        if action.action_type == "click":

            if action.frame_sequence != current_frame_sequence:
                return False, "Action does not reference the latest frame."

            if action.x is None or action.y is None:
                return False, "Click coordinates are missing."

            if (
                isinstance(action.x, bool)
                or isinstance(action.y, bool)
                or not isinstance(action.x, int)
                or not isinstance(action.y, int)
            ):
                return False, "Click coordinates must be integers."

            if screen_width <= 0 or screen_height <= 0:
                return False, "Invalid screen dimensions."

            if not (
                0 <= action.x < screen_width
                and 0 <= action.y < screen_height
            ):
                return False, "Coordinates are outside the screen."

        elif action.action_type == "open_app":

            application = (
                action.application.strip().lower()
                if isinstance(action.application, str)
                else None
            )

            if application not in self.allowed_applications:
                return False, "Application is not allowed."

        elif action.action_type != "describe":
            return False, "Unsupported action type."

        return True, "Action passed validation."

