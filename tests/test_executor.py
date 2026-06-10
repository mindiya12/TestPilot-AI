import subprocess
from unittest.mock import patch, MagicMock
from src.agents.executor import run_executor, _parse_output, _is_code_error
from src.state import initial_state


_ALL_PASS = """collecting ... collected 2 items

tmp/testpilot_generated.py::test_happy_path_login PASSED  [ 50%]
tmp/testpilot_generated.py::test_invalid_password PASSED  [100%]

============================== 2 passed in 5.23s =============================="""

_ONE_FAIL = """collecting ... collected 2 items

tmp/testpilot_generated.py::test_happy_path_login PASSED  [ 50%]
tmp/testpilot_generated.py::test_invalid_password FAILED  [100%]

=========================== short test summary info ===========================
FAILED tmp/testpilot_generated.py::test_invalid_password - AssertionError: Locator expected to contain text
========================= 1 failed, 1 passed in 8.45s ========================="""

_SYNTAX_ERR = """collecting ... collected 0 items / 1 error

ERROR collecting tmp/testpilot_generated.py
SyntaxError: invalid syntax (testpilot_generated.py, line 5)

============================== 1 error in 0.12s =============================="""


# ── Unit tests for parsing helpers ───────────────────────────────────────────

def test_parse_output_all_passing():
    result = _parse_output(_ALL_PASS, "")
    assert result["passed"] == 2
    assert result["failed"] == 0
    assert result["total"]  == 2
    assert len(result["test_details"]) == 2
    assert all(t["status"] == "PASSED" for t in result["test_details"])


def test_parse_output_with_one_failure():
    result = _parse_output(_ONE_FAIL, "")
    assert result["passed"] == 1
    assert result["failed"] == 1
    failed = [t for t in result["test_details"] if t["status"] == "FAILED"]
    assert failed[0]["name"] == "test_invalid_password"


def test_is_code_error_true_for_syntax_error():
    assert _is_code_error(_SYNTAX_ERR, "SyntaxError: invalid syntax", 2) is True


def test_is_code_error_false_for_test_failure():
    assert _is_code_error(_ONE_FAIL, "", 1) is False


# ── Integration tests for run_executor ───────────────────────────────────────

def test_executor_success(state_with_code):
    """Clean pytest run populates execution_results and clears error."""
    mock_proc = MagicMock()
    mock_proc.stdout     = _ALL_PASS
    mock_proc.stderr     = ""
    mock_proc.returncode = 0

    with patch("src.agents.executor.subprocess.run", return_value=mock_proc):
        result = run_executor(state_with_code)

    assert result["error"] == ""
    assert result["execution_results"]["passed"] == 2
    assert result["execution_results"]["failed"] == 0


def test_executor_routes_back_on_code_error(state_with_code):
    """Syntax error in pytest output increments retry_count and sets error."""
    mock_proc = MagicMock()
    mock_proc.stdout     = _SYNTAX_ERR
    mock_proc.stderr     = "SyntaxError: invalid syntax"
    mock_proc.returncode = 2

    with patch("src.agents.executor.subprocess.run", return_value=mock_proc):
        result = run_executor(state_with_code)

    assert result["error"] != ""
    assert result["retry_count"] == 1


def test_executor_timeout_sets_error(state_with_code):
    """subprocess.TimeoutExpired is caught and returned as a state error."""
    with patch("src.agents.executor.subprocess.run",
               side_effect=subprocess.TimeoutExpired(cmd="pytest", timeout=120)):
        result = run_executor(state_with_code)

    assert "timed out" in result["error"].lower()


def test_executor_empty_code_returns_error():
    """Empty generated_code returns error without touching subprocess."""
    state = initial_state("url", "https://example.com")
    result = run_executor(state)

    assert result["error"] != ""
    assert "empty" in result["error"].lower()