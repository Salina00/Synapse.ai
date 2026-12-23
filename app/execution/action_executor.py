import subprocess
from typing import Dict, List, Optional, Tuple

from app.execution.action_validator import ActionRequest


ALLOWED_APPLICATION_COMMANDS: Dict[str, List[str]] = {
    "calculator": ["calc.exe"],
    "notepad": ["notepad.exe"],
}


class ActionExecutor:

    def __init__(self) -> None:
        self.allowed_applications: Dict[str, List[str]] = {
            name: list(cmd)
            for name, cmd in ALLOWED_APPLICATION_COMMANDS.items()
        }

    def execute_validated(
        self,
        action: Optional[ActionRequest],
        is_valid: bool,
        validation_message: str = "Action failed validation."
    ) -> Tuple[bool, str]:
        """Execute an action only if validation succeeded."""
        if not is_valid:
            return False, f"Execution blocked: {validation_message}"
        return self.execute(action)

    def execute(self, action: Optional[ActionRequest]) -> Tuple[bool, str]:
        """Safely execute allowlisted actions without invoking a shell."""
        if action is None:
            return False, "Unsupported action type."

        if action.action_type == "open_app":

            raw_application = action.application
            if not isinstance(raw_application, str):
                return False, "Application is not allowed."

            application = raw_application.strip().lower()
            command = self.allowed_applications.get(application)

            if command is None:
                return False, "Application is not allowed."

            try:
                subprocess.Popen(command)
            except (FileNotFoundError, PermissionError, OSError, subprocess.SubprocessError) as exc:
                return False, f"Failed to launch {application}: {exc}"

            return True, f"Opening {application}."

        return False, "Unsupported action type."
