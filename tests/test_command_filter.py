from app.command.command_filter import CommandFilter


def test_supported_command():
    command_filter = CommandFilter()
    is_valid, result = command_filter.filter_command("Open Calculator")
    assert is_valid is True
    assert result == "open calculator"


def test_unsupported_command():
    command_filter = CommandFilter()
    is_valid, result = command_filter.filter_command("Hi")
    assert is_valid is False
    assert result == "Command not supported."


def test_empty_and_non_string_input():
    command_filter = CommandFilter()
    is_valid, result = command_filter.filter_command("")
    assert is_valid is False
    assert result == "No command recognized."

    is_valid_none, result_none = command_filter.filter_command(None)  # type: ignore[arg-type]
    assert is_valid_none is False
    assert result_none == "No command recognized."


def test_normalization_and_punctuation():
    command_filter = CommandFilter()
    is_valid, result = command_filter.filter_command("  OPEN   NOTEPAD!  ")
    assert is_valid is True
    assert result == "open notepad"

    is_valid_desc, result_desc = command_filter.filter_command(
        "Describe what is visible on my screen."
    )
    assert is_valid_desc is True
    assert result_desc == "describe what is visible on my screen"


def test_command_aliases():
    command_filter = CommandFilter()
    is_valid, result = command_filter.filter_command("open calculators")
    assert is_valid is True
    assert result == "open calculator"

    is_valid_2, result_2 = command_filter.filter_command("open the notepad")
    assert is_valid_2 is True
    assert result_2 == "open notepad"
