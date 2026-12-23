import re
from typing import Tuple


class CommandFilter:

    def __init__(self) -> None:

        self.allowed_commands = {
            "open calculator",
            "open notepad",
            "describe what is visible on my screen"
        }

        self.command_aliases = {
            "open calculators": "open calculator",
            "open the calculator": "open calculator",
            "launch calculator": "open calculator",
            "open the notepad": "open notepad",
            "launch notepad": "open notepad",
            "describe my screen": "describe what is visible on my screen",
            "describe the screen": "describe what is visible on my screen",
        }

    def normalize(self, recognized_text: str) -> str:
        if not isinstance(recognized_text, str):
            return ""
        text = recognized_text.strip().lower()
        text = re.sub(r"[.!?]+$", "", text).strip()
        return " ".join(text.split())

    def filter_command(self, recognized_text: str) -> Tuple[bool, str]:

        command = self.normalize(recognized_text)

        if not command:
            return False, "No command recognized."

        # Convert recognized variations into standard commands
        command = self.command_aliases.get(command, command)

        if command not in self.allowed_commands:
            return False, "Command not supported."

        return True, command
