import ast
from unittest.mock import patch, MagicMock
from src.agents.code_writer import run_code_writer


_VALID_CODE = '''import pytest
from playwright.sync_api import sync_playwright, expect

BASE_URL = "https://www.saucedemo.com"

@pytest.fixture
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.set_default_timeout(10000)
        yield page
        context.close()
        browser.close()

def test_successful_login(page):
    page.goto(BASE_URL)
    page.fill("#user-name", "standard_user")
    page.fill("#password", "secret_sauce")
    page.click("input[type=\'submit\']")
    expect(page).to_have_url(f"{BASE_URL}/inventory.html")
'''

_INVALID_CODE = "def test_broken(page\n    page.goto('https://example.com')"


def test_valid_code_passes_ast_parse(state_with_scenarios):
    """Generated code that passes ast.parse is stored in state."""
    mock_resp = MagicMock()
    mock_resp.content = _VALID_CODE

    with patch("src.agents.code_writer.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_code_writer(state_with_scenarios)

    assert result["error"] == ""
    ast.parse(result["generated_code"])  # raises SyntaxError if broken


def test_empty_scenarios_returns_error(state_with_context):
    """Empty test_scenarios list returns error without calling LLM."""
    result = run_code_writer(state_with_context)

    assert result["error"] != ""
    assert "empty" in result["error"].lower()


def test_syntax_error_triggers_internal_retry(state_with_scenarios):
    """Invalid Python on first attempt causes one internal retry."""
    invalid_resp = MagicMock()
    invalid_resp.content = _INVALID_CODE

    valid_resp = MagicMock()
    valid_resp.content = _VALID_CODE

    with patch("src.agents.code_writer.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.side_effect = [invalid_resp, valid_resp]
        result = run_code_writer(state_with_scenarios)

    assert result["error"] == ""
    ast.parse(result["generated_code"])


def test_prior_error_is_cleared_on_success(state_with_scenarios):
    """Successful generation clears any error left by a prior pipeline stage."""
    state = {**state_with_scenarios, "error": "Executor detected code error"}
    mock_resp = MagicMock()
    mock_resp.content = _VALID_CODE

    with patch("src.agents.code_writer.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_code_writer(state)

    assert result["error"] == ""


def test_markdown_fences_stripped_from_output(state_with_scenarios):
    """Code fenced in ```python``` blocks is cleaned before storing."""
    mock_resp = MagicMock()
    mock_resp.content = f"```python\n{_VALID_CODE}\n```"

    with patch("src.agents.code_writer.ChatGroq") as mock_llm:
        mock_llm.return_value.invoke.return_value = mock_resp
        result = run_code_writer(state_with_scenarios)

    assert result["error"] == ""
    assert "```" not in result["generated_code"]