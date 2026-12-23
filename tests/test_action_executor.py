from unittest.mock import patch

from app.execution.action_executor import ActionExecutor
from app.execution.action_validator import ActionRequest


def test_execute_calculator():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="calculator",
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute(action)

        assert success is True
        assert message == "Opening calculator."
        mock_popen.assert_called_once_with(["calc.exe"])


def test_execute_notepad():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="notepad",
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute(action)

        assert success is True
        assert message == "Opening notepad."
        mock_popen.assert_called_once_with(["notepad.exe"])


def test_reject_unsupported_application():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="browser",
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute(action)

        assert success is False
        assert message == "Application is not allowed."
        mock_popen.assert_not_called()


def test_reject_missing_application():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application=None,
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute(action)

        assert success is False
        assert message == "Application is not allowed."
        mock_popen.assert_not_called()


def test_reject_unsupported_action():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="describe",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
    )

    success, message = executor.execute(action)

    assert success is False
    assert message == "Unsupported action type."


def test_reject_none_action():
    executor = ActionExecutor()
    success, message = executor.execute(None)

    assert success is False
    assert message == "Unsupported action type."


def test_subprocess_file_not_found():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="calculator",
    )

    with patch(
        "app.execution.action_executor.subprocess.Popen",
        side_effect=FileNotFoundError("calc.exe not found"),
    ):
        success, message = executor.execute(action)

    assert success is False
    assert "Failed to launch calculator" in message


def test_subprocess_os_error():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="notepad",
    )

    with patch(
        "app.execution.action_executor.subprocess.Popen",
        side_effect=OSError("Permission denied"),
    ):
        success, message = executor.execute(action)

    assert success is False
    assert "Failed to launch notepad" in message


def test_execute_validated_blocks_when_invalid():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="calculator",
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute_validated(
            action,
            is_valid=False,
            validation_message="Instruction has changed.",
        )

        assert success is False
        assert "Execution blocked" in message
        assert "Instruction has changed." in message
        mock_popen.assert_not_called()


def test_execute_validated_allows_when_valid():
    executor = ActionExecutor()

    action = ActionRequest(
        action_type="open_app",
        frame_sequence=1,
        frame_captured_at=0,
        instruction_version=1,
        application="Calculator",
    )

    with patch("app.execution.action_executor.subprocess.Popen") as mock_popen:
        success, message = executor.execute_validated(
            action,
            is_valid=True,
            validation_message="Action passed validation.",
        )

        assert success is True
        assert message == "Opening calculator."
        mock_popen.assert_called_once_with(["calc.exe"])
