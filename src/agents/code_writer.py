import os
import ast
import re
import json
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

_SYSTEM_PROMPT = """You are an expert Playwright Python test engineer.

Given a list of test scenarios in JSON and a page context, write a single complete executable pytest file using the Playwright sync API.

CRITICAL: Return ONLY valid Python code. No markdown fences, no explanation text, no preamble.
Your entire response must be a valid Python file starting with the import statements.

REQUIRED FILE STRUCTURE — follow this exactly:

    import pytest
    from playwright.sync_api import sync_playwright, expect

    BASE_URL = "https://the-target-url.com"


    @pytest.fixture
    def page():
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            yield page
            context.close()
            browser.close()


    def test_scenario_name(page):
        page.goto(BASE_URL)
        # test body


PLAYWRIGHT PATTERNS — use exactly these and nothing else:

    # Fill an input by CSS selector
    page.fill("#user-name", "standard_user")
    page.fill("input[name='password']", "secret_sauce")

    # Click a button by CSS selector
    page.click("input[type='submit']")

    # Click a button by visible text (when no CSS selector available)
    page.click("text=Login")

    # Assert the current URL
    expect(page).to_have_url("https://www.example.com/dashboard")

    # Assert an element contains text
    expect(page.locator(".error-message-container")).to_contain_text("Username is required")

    # Assert an element is visible
    expect(page.locator("#success-banner")).to_be_visible()

    # Assert an element is NOT visible
    expect(page.locator("#error")).not_to_be_visible()

    # Navigate back in browser history
    page.go_back()

    # Double-click an element
    page.dblclick("input[type='submit']")

    # Fill whitespace to test whitespace-only input
    page.fill("#user-name", "   ")

STRICTLY FORBIDDEN — never generate these:

    FORBIDDEN: import time / time.sleep()    → use expect() which auto-retries
    FORBIDDEN: page.wait_for_timeout(n)      → use expect() which auto-retries
    FORBIDDEN: async def test_...            → sync API only, never async
    FORBIDDEN: page.query_selector(...)      → use page.locator() instead
    FORBIDDEN: assert some_condition         → use expect() only, never assert
    FORBIDDEN: page.wait_for_selector(...)   → use expect(locator).to_be_visible()

SELECTOR RULES:
    - selector_hints starting with # or . or a tag → use directly as CSS selector
    - selector_hints that are plain text (e.g. "Login") → use as: page.click("text=Login")

STRUCTURE RULES:
    - Exactly one @pytest.fixture named 'page' at the top
    - One test function per scenario, named test_<scenario_name>
    - Every test function begins with page.goto(BASE_URL)
    - No test classes, no helper functions, no extra fixtures"""


def _strip_fences(text: str) -> str:
    """Strip markdown code fences the LLM sometimes wraps code in."""
    text = text.strip()
    text = re.sub(r"^```(?:python)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _build_user_message(
    scenarios: list,
    page_context: str,
    raw_input: str,
    error_context: str = "",
) -> str:
    parts = [
        f"Target: {raw_input}",
        "",
        "Page context:",
        page_context,
        "",
        "Test scenarios (JSON):",
        json.dumps(scenarios, indent=2),
    ]
    if error_context:
        parts += [
            "",
            "PREVIOUS ATTEMPT FAILED — fix every one of these errors before returning:",
            error_context,
        ]
    parts += ["", "Write the complete pytest file now."]
    return "\n".join(parts)


def _call_llm(llm, scenarios, page_context, raw_input, error_context="") -> str:
    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=_build_user_message(scenarios, page_context, raw_input, error_context)),
    ]
    response = llm.invoke(messages)
    return _strip_fences(response.content)


def run_code_writer(state: dict) -> dict:
    """
    Agent 3 — Code Writer

    Converts test_scenarios JSON into a complete, executable Playwright
    Python pytest file. Validates syntax with ast.parse() before returning.
    If invalid, retries once internally with the syntax error appended.

    When routed back by the pipeline after an Executor failure, state['error']
    will contain the execution error — the Code Writer includes this in its
    prompt to produce a targeted fix.

    Reads:  state['test_scenarios'], state['page_context'], state['raw_input'],
            state['error'] (prior execution error if retrying), state['retry_count']
    Writes: state['generated_code']  (or state['error'] on hard failure)
    """
    scenarios = state.get("test_scenarios", [])
    page_context = state.get("page_context", "")
    raw_input = state.get("raw_input", "")
    prior_error = state.get("error", "")
    retry_count = state.get("retry_count", 0)

    if not scenarios:
        return {**state, "error": "Code Writer: test_scenarios is empty"}

    try:
        llm = ChatGroq(
            api_key=os.getenv("GROQ_API_KEY"),
            model="llama-3.3-70b-versatile",
            temperature=0.1,  # low: we need correct syntax, not creativity
        )

        # First attempt — include any prior execution error from the Executor
        code = _call_llm(llm, scenarios, page_context, raw_input, error_context=prior_error)

        # Validate with ast.parse() — catches syntax errors before execution
        try:
            ast.parse(code)
            return {**state, "generated_code": code, "error": "", "retry_count": retry_count}

        except SyntaxError as e:
            # Internal retry: give the LLM the exact error and line
            syntax_err = f"SyntaxError at line {e.lineno}: {e.msg}\nProblematic text: {e.text}"
            code = _call_llm(llm, scenarios, page_context, raw_input, error_context=syntax_err)

            try:
                ast.parse(code)
                return {**state, "generated_code": code, "error": "", "retry_count": retry_count}
            except SyntaxError as e2:
                return {
                    **state,
                    "error": f"Code Writer: syntax error after internal retry — {e2}",
                    "retry_count": retry_count + 1,
                }

    except Exception as e:
        return {**state, "error": f"Code Writer: LLM call failed — {str(e)}"}