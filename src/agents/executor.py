import sys
import re
import subprocess
from pathlib import Path

GENERATED_TEST_PATH = Path("tmp") / "testpilot_generated.py"
ALLURE_RESULTS_DIR  = Path("allure-results")


def _parse_output(stdout: str, stderr: str) -> dict:
    """
    Parse pytest -v --tb=short output into structured results.
    Uses separate regexes for each count — handles any ordering in the summary line.
    """
    results = {
        "passed":       0,
        "failed":       0,
        "errors":       0,
        "total":        0,
        "duration":     "",
        "test_details": [],   # [{name, status, message}]
        "summary_line": "",
        "raw_stdout":   stdout,
        "raw_stderr":   stderr,
    }

    # --- Individual test lines from -v output ---
    # Format: "path/file.py::test_name PASSED    [ 14%]"
    for line in stdout.splitlines():
        match = re.search(r"::(\w+)\s+(PASSED|FAILED|ERROR)", line)
        if match:
            results["test_details"].append({
                "name":    match.group(1),
                "status":  match.group(2),
                "message": "",
            })

    # --- Summary counts (order varies: "1 failed, 6 passed" or "6 passed, 1 failed") ---
    passed_m  = re.search(r"(\d+) passed",  stdout)
    failed_m  = re.search(r"(\d+) failed",  stdout)
    errors_m  = re.search(r"(\d+) error",   stdout)
    duration_m = re.search(r"in ([\d.]+)s", stdout)

    results["passed"]   = int(passed_m.group(1))   if passed_m   else 0
    results["failed"]   = int(failed_m.group(1))   if failed_m   else 0
    results["errors"]   = int(errors_m.group(1))   if errors_m   else 0
    results["duration"] = duration_m.group(1) + "s" if duration_m else ""
    results["total"]    = results["passed"] + results["failed"] + results["errors"]

    # --- Failure messages from short test summary section ---
    # Format: "FAILED path::test_name - AssertionError: ..."
    failure_msgs = {}
    for line in stdout.splitlines():
        fm = re.match(r"FAILED\s+[^:]+::(\w+)\s+-\s+(.+)", line)
        if fm:
            failure_msgs[fm.group(1)] = fm.group(2).strip()[:400]

    for detail in results["test_details"]:
        if detail["name"] in failure_msgs:
            detail["message"] = failure_msgs[detail["name"]]

    # --- Summary line for the Reporter ---
    summary_m = re.search(r"=+ (.+?) =+\s*$", stdout, re.MULTILINE)
    if summary_m:
        results["summary_line"] = summary_m.group(1).strip()

    return results


def _is_code_error(stdout: str, stderr: str, returncode: int) -> bool:
    """
    Returns True if pytest failed because the generated code is broken
    (syntax error, import error, no tests collected).
    These route back to the Code Writer.

    Returns False for legitimate test failures — those go to the Reporter.
    """
    combined = (stdout + stderr).lower()

    if returncode == 4:                              # pytest usage/collection error
        return True
    if "collected 0 items" in combined:             # no tests found
        return True
    if "syntaxerror" in combined:
        return True
    if "importerror" in combined or "modulenotfounderror" in combined:
        return True

    return False


def run_executor(state: dict) -> dict:
    """
    Agent 4 — Executor

    Writes generated_code to tmp/testpilot_generated.py, runs pytest via
    subprocess, and parses the results.

    Uses sys.executable -m pytest to guarantee the same venv Python is used —
    avoids PATH confusion on Windows.

    Routing:
    - Code-level error (syntax/import/no collection) and retry_count < 2
      → sets state['error'] so the pipeline routes back to Code Writer
    - Legitimate test results (pass or fail)
      → sets state['execution_results'] and flows to Reporter

    Reads:  state['generated_code'], state['retry_count']
    Writes: state['execution_results']  (or state['error'] to trigger retry)
    """
    code        = state.get("generated_code", "")
    retry_count = state.get("retry_count", 0)

    if not code:
        return {**state, "error": "Executor: generated_code is empty"}

    # Ensure directories exist
    GENERATED_TEST_PATH.parent.mkdir(exist_ok=True)
    ALLURE_RESULTS_DIR.mkdir(exist_ok=True)

    # Write to disk
    GENERATED_TEST_PATH.write_text(code, encoding="utf-8")

    # Run pytest — use sys.executable so we always use the active venv
    cmd = [
        sys.executable, "-m", "pytest",
        str(GENERATED_TEST_PATH),
        "--alluredir", str(ALLURE_RESULTS_DIR),
        "-v",
        "--tb=short",
        "--no-header",
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,   # 5-minute hard limit for the whole suite
        )
    except subprocess.TimeoutExpired:
        return {**state, "error": "Executor: pytest timed out after 5 minutes"}
    except Exception as e:
        return {**state, "error": f"Executor: failed to launch pytest — {e}"}

    stdout     = result.stdout
    stderr     = result.stderr
    returncode = result.returncode

    # --- Route back to Code Writer if the code itself is broken ---
    if _is_code_error(stdout, stderr, returncode):
        error_detail = (stderr or stdout)[:600]
        if retry_count < 2:
            return {
                **state,
                "error":       f"Executor detected code error (routing to Code Writer):\n{error_detail}",
                "retry_count": retry_count + 1,
            }
        else:
            # Exhausted retries — surface the error to the user
            return {
                **state,
                "execution_results": {
                    "passed": 0, "failed": 0, "total": 0,
                    "error_type": "code_error",
                    "raw_stdout": stdout,
                    "raw_stderr": stderr,
                },
                "error": f"Code Writer failed after {retry_count} retries:\n{error_detail}",
            }

    # --- Normal results — pass or fail, these go to the Reporter ---
    execution_results = _parse_output(stdout, stderr)
    execution_results["returncode"] = returncode

    return {**state, "execution_results": execution_results, "error": ""}