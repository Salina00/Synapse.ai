import asyncio
import time

import pytest

from app.execution.action_validator import ActionRequest, ActionValidator
from app.intelligence.instruction_manager import InstructionManager


@pytest.mark.asyncio
async def test_instruction_change():
    manager = InstructionManager()
    validator = ActionValidator(max_frame_age=3.0)

    # Step 1: User gives the first instruction
    old_version = manager.update_instruction("open notepad")
    assert old_version == 1

    # Step 2: Simulate brief AI processing
    await asyncio.sleep(0.05)

    # Step 3: User changes the instruction mid-flight
    new_version = manager.update_instruction("open calculator")
    assert new_version == 2
    assert manager.is_current_instruction(old_version) is False
    assert manager.is_current_instruction(new_version) is True

    # Step 4: Old AI result arrives with old instruction version
    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=old_version,
        application="notepad",
    )

    # Step 5: Validator must reject the stale result
    is_valid, message = validator.validate(
        action=action,
        current_frame_sequence=1,
        current_instruction_version=new_version,
        screen_width=1920,
        screen_height=1080,
    )

    assert is_valid is False
    assert message == "Instruction has changed."
