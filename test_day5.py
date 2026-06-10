from src.state import initial_state
from src.agents.analyzer import run_analyzer
from src.agents.scenario_generator import run_scenario_generator
from src.agents.code_writer import run_code_writer
from src.agents.executor import run_executor
from src.agents.reporter import run_reporter

state = initial_state("url", "https://www.saucedemo.com")

state = run_analyzer(state)
if state.get("error"): print("Analyzer failed:", state["error"]); exit(1)
print("Analyzer:           OK")

state = run_scenario_generator(state)
if state.get("error"): print("Scenario Generator failed:", state["error"]); exit(1)
print(f"Scenario Generator: OK  ({len(state['test_scenarios'])} scenarios)")

state = run_code_writer(state)
if state.get("error"): print("Code Writer failed:", state["error"]); exit(1)
print("Code Writer:        OK")

print("Executor:           running...", flush=True)
state = run_executor(state)
results = state.get("execution_results", {})
if not results and state.get("error"):
    print("Executor failed:", state["error"]); exit(1)
print(f"Executor:           OK  ({results.get('passed')}/{results.get('total')} passed)")

state = run_reporter(state)
if state.get("error"): print("Reporter failed:", state["error"]); exit(1)
print("Reporter:           OK\n")

print("=" * 60)
print("REPORT SUMMARY")
print("=" * 60)
print(state["report_summary"])