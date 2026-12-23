
import time

from app.execution.action_validator import (
    ActionRequest,
    ActionValidator
)


def test_valid_action():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=12,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is True
    assert message == "Action passed validation."


def test_outdated_screenshot():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic() - 2.0,
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=12,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Screenshot is too old."

def test_changed_instruction():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=12,
        current_instruction_version=2,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Instruction has changed."

def test_invalid_coordinates():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=2000,
        y=1200
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=12,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Coordinates are outside the screen."

def test_missing_coordinates():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic(),
        instruction_version=1
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=12,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Click coordinates are missing."

def test_action_from_older_frame():
    validator = ActionValidator(max_frame_age=1.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=13,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Action does not reference the latest frame."

def test_recent_description_from_older_frame():
    validator = ActionValidator(max_frame_age=3.0)

    action = ActionRequest(
        action_type="describe",
        frame_sequence=12,
        frame_captured_at=time.monotonic() - 0.5,
        instruction_version=1
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=15,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is True
    assert message == "Action passed validation."

def test_click_from_older_frame():
    validator = ActionValidator(max_frame_age=3.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=12,
        frame_captured_at=time.monotonic() - 0.5,
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=15,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Action does not reference the latest frame."

def test_valid_click_on_latest_frame():
    validator = ActionValidator(max_frame_age=3.0)

    action = ActionRequest(
        action_type="click",
        frame_sequence=15,
        frame_captured_at=time.monotonic() - 0.5,
        instruction_version=1,
        x=500,
        y=300
    )

    is_valid, message = validator.validate(
        action,
        current_frame_sequence=15,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is True
    assert message == "Action passed validation."
def test_valid_open_app():

    validator = ActionValidator()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        application="calculator"
    )

    is_valid, message = validator.validate(
        action=action,
        current_frame_sequence=1,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is True
    assert message == "Action passed validation."
def test_reject_unsupported_application():

    validator = ActionValidator()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        application="browser"
    )

    is_valid, message = validator.validate(
        action=action,
        current_frame_sequence=1,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Application is not allowed."
def test_reject_missing_application():

    validator = ActionValidator()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        application=None
    )

    is_valid, message = validator.validate(
        action=action,
        current_frame_sequence=1,
        current_instruction_version=1,
        screen_width=1920,
        screen_height=1080
    )

    assert is_valid is False
    assert message == "Application is not allowed."


def test_reject_future_frame():
    validator = ActionValidator()
    action = ActionRequest(
        action_type="describe",
        frame_sequence=10,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
    )
    is_valid, message = validator.validate(action, 5, 1, 1920, 1080)
    assert is_valid is False
    assert message == "Action references a future frame."


def test_reject_unsupported_action_type():
    validator = ActionValidator()
    action = ActionRequest(
        action_type="delete_file",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
    )
    is_valid, message = validator.validate(action, 1, 1, 1920, 1080)
    assert is_valid is False
    assert message == "Unsupported action type."


def test_reject_negative_and_boolean_coordinates():
    validator = ActionValidator()
    neg = ActionRequest(
        action_type="click",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=-10,
        y=50,
    )
    is_valid, message = validator.validate(neg, 1, 1, 1920, 1080)
    assert is_valid is False
    assert message == "Coordinates are outside the screen."

    bool_coord = ActionRequest(
        action_type="click",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=True,  # type: ignore[arg-type]
        y=50,
    )
    is_valid_b, message_b = validator.validate(bool_coord, 1, 1, 1920, 1080)
    assert is_valid_b is False
    assert message_b == "Click coordinates must be integers."


def test_reject_invalid_screen_dimensions_and_none_action():
    validator = ActionValidator()
    assert validator.validate(None, 1, 1, 1920, 1080) == (False, "Action request is missing.")

    action = ActionRequest(
        action_type="click",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        x=10,
        y=10,
    )
    assert validator.validate(action, 1, 1, 0, 1080) == (False, "Invalid screen dimensions.")


def test_valid_open_app_case_insensitive():
    validator = ActionValidator()
    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=time.monotonic(),
        instruction_version=1,
        application="  Notepad ",
    )
    is_valid, message = validator.validate(action, 1, 1, 1920, 1080)
    assert is_valid is True
    assert message == "Action passed validation."
