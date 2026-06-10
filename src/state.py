from typing import TypedDict, List, Dict, Any


class TestPilotState(TypedDict):
    """
    Shared state that flows through the entire LangGraph pipeline.
    Each agent reads from it and returns an updated copy.
    """
    input_type: str                       # "url" or "user_story"
    raw_input: str                        # the URL or feature description
    page_context: str                     # Analyzer output
    test_scenarios: List[Dict[str, Any]]  # Scenario Generator output
    generated_code: str                   # Code Writer output
    execution_results: Dict[str, Any]     # Executor output
    report_summary: str                   # Reporter output
    error: str                            # any pipeline error
    retry_count: int                      # Code Writer retry tracker


def initial_state(input_type: str, raw_input: str) -> TestPilotState:
    """Returns a clean state with all fields set to safe empty defaults."""
    return TestPilotState(
        input_type=input_type,
        raw_input=raw_input,
        page_context="",
        test_scenarios=[],
        generated_code="",
        execution_results={},
        report_summary="",
        error="",
        retry_count=0,
    )