import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from src.tools.page_scraper import scrape_page, format_page_context

load_dotenv()

_SYSTEM_PROMPT = """You are a QA test analyst. Given a user story or feature description,
produce a structured analysis that will be used to generate automated Playwright test cases.

Extract and clearly list:
1. Actor — who is performing the action
2. Primary action — what they are doing
3. Expected outcome — what should happen on success
4. Preconditions — what must be true before the test runs
5. UI elements likely involved — forms, buttons, inputs, pages, navigation
6. Implicit validation rules — what the story implies about error handling

Be specific and concrete. Use plain text, not markdown."""


def run_analyzer(state: dict) -> dict:
    """
    Agent 1 — Analyzer

    URL mode:        Playwright scrapes the page → structured DOM context string
    User story mode: LLM extracts actor, action, outcome, UI elements

    Reads:  state['input_type'], state['raw_input']
    Writes: state['page_context']  (or state['error'] on failure)
    """
    input_type = state.get("input_type", "user_story")
    raw_input = state.get("raw_input", "").strip()

    if not raw_input:
        return {**state, "error": "Analyzer: raw_input is empty"}

    # ── URL mode ────────────────────────────────────────────────────────────
    if input_type == "url":
        try:
            scraped = scrape_page(raw_input)
            page_context = format_page_context(scraped)
            return {**state, "page_context": page_context}
        except Exception as e:
            return {**state, "error": f"Analyzer (scraper) failed: {str(e)}"}

    # ── User story mode ──────────────────────────────────────────────────────
    try:
        llm = ChatGroq(
            api_key=os.getenv("GROQ_API_KEY"),
            model="llama-3.3-70b-versatile",
            temperature=0.1,
        )
        messages = [
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=f"Analyse this for test generation:\n\n{raw_input}"),
        ]
        response = llm.invoke(messages)
        return {**state, "page_context": response.content}

    except Exception as e:
        return {**state, "error": f"Analyzer (LLM) failed: {str(e)}"}