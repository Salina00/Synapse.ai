import re
from typing import Dict, Optional


class ActionMapper:

    def __init__(self) -> None:

        self.command_mapping: Dict[str, Dict[str, Optional[str]]] = {
            "open calculator": {
                "action_type": "open_app",
                "application": "calculator"
            },

            "open notepad": {
                "action_type": "open_app",
                "application": "notepad"
            },

            "describe what is visible on my screen": {
                "action_type": "describe",
                "application": None
            }
        }

    def map_command(self, command: Optional[str]) -> Optional[Dict[str, Optional[str]]]:

        if not isinstance(command, str):
            return None

        normalized = re.sub(r"[.!?]+$", "", command.strip().lower()).strip()
        normalized = " ".join(normalized.split())

        action = self.command_mapping.get(normalized)

        if action is None:
            return None

        return action.copy()
