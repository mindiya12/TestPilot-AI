import json
from unittest.mock import patch, MagicMock
from src.agents.scenario_generator import run_scenario_generator


_VALID_JSON = json.dumps([
    {
        "name": "happy_path_login",
        "type": "happy_path",
        "description": "Successful login",
        "precondition": "Valid credentials exist",
        "steps": ["Go to page", "Fill credentials", "Click login"],
        "assertion": "Redirected to inventory",
        "selector_hints": ["#user-name", "#password"],
    },
    {
        "name": "invalid_password",
        "type": "negative",
        "description": "Login with wrong password",
        "precondition": "Valid username exists",
        "steps": ["Go to page", "Fill wrong password", "Click login"],
        "assertion": "Error message shown",
        "selector_hints": ["#user-name", "#password"],
    },
])


def test_valid_json_produces_scenarios(state_with_context):
    """LLM returning valid JSON array produces a populated test_scenarios list."""
    mock_resp = MagicMock()
    mock_resp.content = _VALID_JSON

    with patch("src.agents.scenario_generator.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_scenario_generator(state_with_context)

    assert result["error"] == ""
    assert len(result["test_scenarios"]) == 2
    assert result["test_scenarios"][0]["name"] == "happy_path_login"


def test_markdown_fences_are_stripped(state_with_context):
    """JSON wrapped in ```json fences is still parsed correctly."""
    mock_resp = MagicMock()
    mock_resp.content = f"```json\n{_VALID_JSON}\n```"

    with patch("src.agents.scenario_generator.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_scenario_generator(state_with_context)

    assert result["error"] == ""
    assert len(result["test_scenarios"]) == 2


def test_empty_page_context_returns_error(base_state):
    """Missing page_context short-circuits before the LLM is called."""
    result = run_scenario_generator(base_state)

    assert result["error"] != ""
    assert "empty" in result["error"].lower()


def test_non_json_response_sets_error(state_with_context):
    """Plain-text LLM response sets a JSON parse error."""
    mock_resp = MagicMock()
    mock_resp.content = "Sure, here are some test ideas for the login page..."

    with patch("src.agents.scenario_generator.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_scenario_generator(state_with_context)

    assert result["error"] != ""


def test_incomplete_scenarios_are_filtered(state_with_context):
    """Scenarios missing required fields are dropped; valid ones are kept."""
    mixed = json.dumps([
        {
            "name": "valid_scenario",
            "type": "happy_path",
            "description": "Valid",
            "steps": ["step 1"],
            "assertion": "something",
        },
        {
            "name": "no_steps_scenario",
            "type": "negative",
            "description": "Missing steps field",
            "assertion": "something",
        },
    ])
    mock_resp = MagicMock()
    mock_resp.content = mixed

    with patch("src.agents.scenario_generator.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_scenario_generator(state_with_context)

    assert result["error"] == ""
    assert len(result["test_scenarios"]) == 1
    assert result["test_scenarios"][0]["name"] == "valid_scenario"