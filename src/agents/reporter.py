import os
import json
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

_SYSTEM_PROMPT = """You are a QA lead summarizing automated test results for a developer.

Given test execution results and the original test scenarios, write a clear plain-text summary.

Structure it as:
1. One headline sentence with the overall result (e.g. "7 of 8 tests passed in 18.9s.")
2. What passed — one short sentence grouping the passing tests.
3. What failed — for each failure: what was being tested, the exact assertion that failed,
   and what this reveals about the actual application behavior.
4. One actionable insight — what the developer should look at next.

Rules:
- Plain text only. No markdown, no bullet symbols, no headers.
- Reference the actual error message text when describing failures.
- Be specific. "The test failed" is not useful. "SauceDemo returned X instead of Y" is.
- Stay under 220 words."""


def run_reporter(state: dict) -> dict:
    """
    Agent 5 — Reporter

    Takes execution_results and generates a plain-English summary for the
    Streamlit UI. Falls back to a simple text summary if the LLM call fails
    so the pipeline never silently dies on the last step.

    Reads:  state['execution_results'], state['test_scenarios'], state['raw_input']
    Writes: state['report_summary']
    """
    execution_results = state.get("execution_results", {})
    test_scenarios    = state.get("test_scenarios", [])
    raw_input         = state.get("raw_input", "")

    if not execution_results:
        return {**state, "error": "Reporter: execution_results is empty"}

    passed   = execution_results.get("passed",  0)
    failed   = execution_results.get("failed",  0)
    total    = execution_results.get("total",   0)
    duration = execution_results.get("duration", "")
    details  = execution_results.get("test_details", [])

    # Build the context message — give the LLM numbers, names, and actual error text
    lines = [
        f"Target: {raw_input}",
        f"Result: {passed} passed, {failed} failed out of {total} tests in {duration}",
        "",
        "Individual test results:",
    ]
    for d in details:
        msg = d.get("message", "")
        if msg:
            lines.append(f"  {d['status']}: {d['name']} — {msg}")
        else:
            lines.append(f"  {d['status']}: {d['name']}")

    lines += ["", "Test scenario descriptions:"]
    scenario_lookup = {s["name"]: s for s in test_scenarios}
    for d in details:
        s = scenario_lookup.get(d["name"], {})
        if s:
            lines.append(f"  {d['name']} ({s.get('type', '')}): {s.get('description', '')}")

    try:
        llm = ChatGroq(
            api_key=os.getenv("GROQ_API_KEY"),
            model="llama-3.3-70b-versatile",
            temperature=0.2,
        )
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content="\n".join(lines)),
        ]
        response    = llm.invoke(messages)
        report_summary = response.content

    except Exception as e:
        # Fallback: plain summary without LLM so the UI still gets something useful
        if failed == 0:
            report_summary = f"All {total} tests passed in {duration}."
        else:
            failed_names = [d["name"] for d in details if d["status"] != "PASSED"]
            report_summary = (
                f"{passed} of {total} tests passed in {duration}.\n"
                f"Failed: {', '.join(failed_names)}.\n"
                f"(LLM summary unavailable: {e})"
            )

    return {**state, "report_summary": report_summary}