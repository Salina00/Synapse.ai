from app.command.action_mapper import ActionMapper


def test_map_calculator():
    mapper = ActionMapper()
    assert mapper.map_command("open calculator") == {
        "action_type": "open_app",
        "application": "calculator",
    }


def test_map_notepad():
    mapper = ActionMapper()
    assert mapper.map_command("open notepad") == {
        "action_type": "open_app",
        "application": "notepad",
    }


def test_map_describe_normalizes_case_and_punctuation():
    mapper = ActionMapper()
    assert mapper.map_command("Describe what is visible on my screen.") == {
        "action_type": "describe",
        "application": None,
    }


def test_map_unsupported_command():
    mapper = ActionMapper()
    assert mapper.map_command("open browser") is None
    assert mapper.map_command("delete all files") is None
    assert mapper.map_command("") is None
    assert mapper.map_command(None) is None


def test_map_returns_copy():
    mapper = ActionMapper()
    first = mapper.map_command("open calculator")
    assert first is not None
    first["application"] = "browser"
    assert mapper.map_command("open calculator") == {
        "action_type": "open_app",
        "application": "calculator",
    }
