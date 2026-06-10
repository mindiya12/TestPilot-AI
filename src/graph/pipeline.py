from langgraph.graph import StateGraph, END, START
from src.state import TestPilotState
from src.agents.analyzer import run_analyzer
from src.agents.scenario_generator import run_scenario_generator
from src.agents.code_writer import run_code_writer
from src.agents.executor import run_executor
from src.agents.reporter import run_reporter


# ── Routing functions ─────────────────────────────────────────────────────────

def _route_after_analyzer(state: dict) -> str:
    return END if state.get("error") else "scenario_generator"

def _route_after_scenario_generator(state: dict) -> str:
    return END if state.get("error") else "code_writer"

def _route_after_code_writer(state: dict) -> str:
    return END if state.get("error") else "executor"

def _route_after_executor(state: dict) -> str:
    """
    Routes back to code_writer when the executor detects a code-level error
    (syntax, import, no collection) and retries remain.
    Routes to reporter for all other outcomes — including legitimate test failures.
    """
    if state.get("error") and state.get("retry_count", 0) < 2:
        return "code_writer"
    return "reporter"


# ── Graph construction ────────────────────────────────────────────────────────

def build_pipeline():
    """
    Assembles and compiles the five-agent TestPilot LangGraph pipeline.

    Flow:
        START → analyzer → scenario_generator → code_writer → executor
                                                      ↑              |
                                                      └─── retry ────┤  (code error only)
                                                                      ↓
                                                               reporter → END
    """
    graph = StateGraph(TestPilotState)

    graph.add_node("analyzer",           run_analyzer)
    graph.add_node("scenario_generator", run_scenario_generator)
    graph.add_node("code_writer",        run_code_writer)
    graph.add_node("executor",           run_executor)
    graph.add_node("reporter",           run_reporter)

    graph.add_edge(START, "analyzer")

    graph.add_conditional_edges(
        "analyzer",
        _route_after_analyzer,
        {"scenario_generator": "scenario_generator", END: END},
    )
    graph.add_conditional_edges(
        "scenario_generator",
        _route_after_scenario_generator,
        {"code_writer": "code_writer", END: END},
    )
    graph.add_conditional_edges(
        "code_writer",
        _route_after_code_writer,
        {"executor": "executor", END: END},
    )
    graph.add_conditional_edges(
        "executor",
        _route_after_executor,
        {"code_writer": "code_writer", "reporter": "reporter"},
    )

    graph.add_edge("reporter", END)

    return graph.compile()


# Compiled once on import — reused across all calls
pipeline = build_pipeline()