"""
Smoke tests — verify all modules import cleanly and the pipeline compiles.
Full mocked unit tests for each agent are added on Day 7.
"""
from src.state import initial_state


def test_initial_state_factory():
    state = initial_state("url", "https://example.com")
    assert state["input_type"]  == "url"
    assert state["raw_input"]   == "https://example.com"
    assert state["page_context"]    == ""
    assert state["test_scenarios"]  == []
    assert state["generated_code"]  == ""
    assert state["error"]           == ""
    assert state["retry_count"]     == 0


def test_agents_importable():
    from src.agents.analyzer          import run_analyzer
    from src.agents.scenario_generator import run_scenario_generator
    from src.agents.code_writer        import run_code_writer
    from src.agents.executor           import run_executor
    from src.agents.reporter           import run_reporter

    assert callable(run_analyzer)
    assert callable(run_scenario_generator)
    assert callable(run_code_writer)
    assert callable(run_executor)
    assert callable(run_reporter)


def test_pipeline_compiles():
    from src.graph.pipeline import pipeline
    assert pipeline is not None


def test_tools_importable():
    from src.tools.page_scraper import scrape_page, format_page_context
    assert callable(scrape_page)
    assert callable(format_page_context)