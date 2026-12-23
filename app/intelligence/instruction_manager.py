import threading
from typing import Optional, Tuple


class InstructionManager:
    """Thread-safe manager for the active user instruction and its version."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.current_instruction: Optional[str] = None
        self.instruction_version: int = 0

    def update_instruction(self, instruction: str) -> int:
        with self._lock:
            self.current_instruction = instruction
            self.instruction_version += 1
            return self.instruction_version

    def get_current_instruction(self) -> Tuple[Optional[str], int]:
        with self._lock:
            return self.current_instruction, self.instruction_version

    def is_current_instruction(self, version: int) -> bool:
        with self._lock:
            return version == self.instruction_version


if __name__ == "__main__":
    manager = InstructionManager()

    version = manager.update_instruction("Open Notepad")
    print("Instruction:", manager.current_instruction)
    print("Version:", version)

    version = manager.update_instruction("Open Calculator")
    print("Instruction:", manager.current_instruction)
    print("Version:", version)
    instruction, version = manager.get_current_instruction()

    print("Current instruction:", instruction)
    print("Current version:", version)
    print("Is version 1 current?", manager.is_current_instruction(1))
    print("Is version 2 current?", manager.is_current_instruction(2))
