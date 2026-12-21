
from dataclasses import dataclass
from typing import Optional
import time


@dataclass
class ActionRequest:
    action_type: str
    frame_sequence: int
    frame_captured_at: float
    instruction_version: int
    x: Optional[int] = None
    y: Optional[int] = None


class ActionValidator:

    def __init__(self, max_frame_age=1.0):
        self.max_frame_age = max_frame_age

    
    def validate(
        self,
        action,
        current_frame_sequence,
        current_instruction_version,
        screen_width,
        screen_height
    ):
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

            if not (
                0 <= action.x < screen_width
                and 0 <= action.y < screen_height
            ):
                return False, "Coordinates are outside the screen."

        elif action.action_type != "describe":
            return False, "Unsupported action type."

        return True, "Action passed validation."
