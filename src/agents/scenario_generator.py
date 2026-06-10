import os
import json
import re
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

_SYSTEM_PROMPT = """You are a senior QA engineer designing automated test scenarios.

Given a description of a web page and its elements, generate a JSON array of test scenarios for Playwright automation.

CRITICAL: Return ONLY a valid JSON array. No markdown fences, no explanation, no preamble.
Your entire response must start with [ and end with ].

Each scenario must follow this exact schema:
{
  "name": "descriptive_snake_case_name",
  "type": "happy_path" | "negative" | "edge_case" | "boundary",
  "description": "one clear sentence of what is being tested",
  "precondition": "what must be true before this test runs",
  "steps": ["concrete action 1", "concrete action 2", "..."],
  "assertion": "specific, observable expected result after the steps",
  "selector_hints": ["real id, name, or CSS selector from the page context"]
}

Diversity requirements — you MUST include:
- At least 1 happy_path  (correct inputs, successful flow)
- At least 2 negative    (wrong password, missing field, invalid format, etc.)
- At least 1 boundary    (empty form submit, max-length string, special characters)
- At least 1 edge_case   (back button, double-click submit, copy-pasted whitespace, etc.)
- Total: 6 to 8 scenarios

Quality rules:
- steps must reference the specific element names, ids, and placeholders from the context
- selector_hints must use real identifiers found in the page context (not invented ones)
- assertions must be concrete: name the expected URL, text, or element that should appear
- negative tests must specify the exact error message or UI state that should appear"""


def _strip_fences(text: str) -> str:
    """Strip markdown code fences LLMs sometimes wrap JSON in."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _validate(scenarios: list) -> list:
    """
    Keep only scenarios that have the required fields and valid steps.
    Fill in optional fields with safe defaults.
    """
    required = {"name", "type", "description", "steps", "assertion"}
    valid = []
    for s in scenarios:
        if not isinstance(s, dict):
            continue
        if not required.issubset(s.keys()):
            continue
        if not isinstance(s.get("steps"), list) or len(s["steps"]) == 0:
            continue
        s.setdefault("precondition", "None")
        s.setdefault("selector_hints", [])
        valid.append(s)
    return valid


def run_scenario_generator(state: dict) -> dict:
    """
    Agent 2 — Scenario Generator

    Takes page_context from the Analyzer and generates a structured list
    of test scenarios in JSON. No code is written yet — that is Agent 3's job.
    Separating scenario planning from code generation produces significantly
    better test coverage than asking the LLM to do both at once.

    Reads:  state['page_context'], state['raw_input']
    Writes: state['test_scenarios']  (or state['error'] on failure)
    """
    page_context = state.get("page_context", "")
    raw_input = state.get("raw_input", "")

    if not page_context:
        return {**state, "error": "Scenario Generator: page_context is empty"}

    # Give the LLM the original target + the structured page context
    user_message = f"Target: {raw_input}\n\n{page_context}"

    try:
        llm = ChatGroq(
            api_key=os.getenv("GROQ_API_KEY"),
            model="llama-3.3-70b-versatile",
            temperature=0.3,  # small amount of creativity for scenario diversity
        )

        messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=f"Generate test scenarios for this page:\n\n{user_message}"),
        ]

        response = llm.invoke(messages)
        raw_text = response.content

        # Parse the JSON — strip fences first in case the LLM added them
        cleaned = _strip_fences(raw_text)
        parsed = json.loads(cleaned)

        if not isinstance(parsed, list):
            return {**state, "error": "Scenario Generator: LLM returned a JSON object, not an array"}

        scenarios = _validate(parsed)

        if len(scenarios) == 0:
            return {
                **state,
                "error": f"Scenario Generator: 0 valid scenarios after validation. Raw: {raw_text[:300]}",
            }

        return {**state, "test_scenarios": scenarios}

    except json.JSONDecodeError as e:
        return {
            **state,
            "error": f"Scenario Generator: JSON parse failed — {e}. Raw output: {raw_text[:300]}",
        }
    except Exception as e:
        return {**state, "error": f"Scenario Generator: failed — {str(e)}"}