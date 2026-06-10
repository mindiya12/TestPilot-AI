import streamlit as st
from src.state import initial_state
from src.agents.analyzer import run_analyzer
from src.agents.scenario_generator import run_scenario_generator
from src.agents.code_writer import run_code_writer
from src.agents.executor import run_executor
from src.agents.reporter import run_reporter

st.set_page_config(
    page_title="TestPilot AI",
    page_icon="🧪",
    layout="wide",
)

st.title("🧪 TestPilot AI")
st.caption("Generate and execute Playwright test suites from a URL or feature description.")
st.divider()

# ── Layout ────────────────────────────────────────────────────────────────────

col_input, col_results = st.columns([1, 2], gap="large")

# ── Input panel ───────────────────────────────────────────────────────────────

with col_input:
    st.subheader("Input")

    mode = st.radio("Mode", ["URL", "User Story"], horizontal=True)

    if mode == "URL":
        raw_input  = st.text_input("Page URL", placeholder="https://example.com/login")
        input_type = "url"
    else:
        raw_input  = st.text_area(
            "Feature description",
            placeholder=(
                "As a user, I want to log in with my email and password "
                "so I can access my dashboard."
            ),
            height=160,
        )
        input_type = "user_story"

    run_button = st.button("▶  Run TestPilot", type="primary", use_container_width=True)

# ── Run pipeline ──────────────────────────────────────────────────────────────

if run_button:
    if not raw_input or not raw_input.strip():
        with col_input:
            st.warning("Please enter a URL or feature description.")
    else:
        state = initial_state(input_type, raw_input.strip())

        with col_results:
            with st.status("Running TestPilot AI...", expanded=True) as status:

                st.write("🔍 Analyzing page...")
                state = run_analyzer(state)
                if state.get("error"):
                    status.update(label="Failed — Analyzer error", state="error")
                    st.session_state["last_result"] = state
                    st.stop()

                st.write("📋 Generating test scenarios...")
                state = run_scenario_generator(state)
                if state.get("error"):
                    status.update(label="Failed — Scenario Generator error", state="error")
                    st.session_state["last_result"] = state
                    st.stop()

                n = len(state["test_scenarios"])
                st.write(f"✍️  Writing test code for {n} scenarios...")
                state = run_code_writer(state)
                if state.get("error"):
                    status.update(label="Failed — Code Writer error", state="error")
                    st.session_state["last_result"] = state
                    st.stop()

                st.write("⚡ Executing tests (headless Chromium)...")
                state = run_executor(state)

                # Pipeline retry: executor detected a code error, not a test failure
                if state.get("error") and state.get("retry_count", 0) < 2:
                    st.write("🔄 Code error detected — rewriting and retrying...")
                    state = run_code_writer(state)
                    if not state.get("error"):
                        st.write("⚡ Re-executing tests...")
                        state = run_executor(state)

                st.write("📊 Generating report...")
                state = run_reporter(state)

                results  = state.get("execution_results", {})
                passed   = results.get("passed", 0)
                failed   = results.get("failed", 0)
                total    = results.get("total",  0)

                if failed == 0 and total > 0:
                    status.update(label=f"✅  {passed}/{total} tests passed", state="complete")
                elif total > 0:
                    status.update(label=f"⚠️  {passed}/{total} passed, {failed} failed", state="complete")
                else:
                    status.update(label="Complete", state="complete")

        st.session_state["last_result"] = state

# ── Results panel ─────────────────────────────────────────────────────────────

with col_results:
    if "last_result" not in st.session_state:
        st.info("Enter a URL or user story on the left and click **▶  Run TestPilot**.")
    else:
        final_state = st.session_state["last_result"]

        if final_state.get("error") and not final_state.get("execution_results"):
            st.error(f"Pipeline error: {final_state['error']}")
        else:
            tab_scenarios, tab_code, tab_results = st.tabs(
                ["📋  Scenarios", "🐍  Generated Code", "📊  Results"]
            )

            # ── Scenarios ────────────────────────────────────────────────────
            with tab_scenarios:
                scenarios = final_state.get("test_scenarios", [])
                if not scenarios:
                    st.info("No scenarios generated.")
                else:
                    st.caption(f"{len(scenarios)} scenarios")
                    icons = {"happy_path": "🟢", "negative": "🔴",
                             "boundary": "🟡", "edge_case": "🔵"}
                    for s in scenarios:
                        icon = icons.get(s.get("type", ""), "⚪")
                        with st.expander(f"{icon} **{s['name']}** — {s['description']}"):
                            st.write(f"**Type:** {s.get('type', '')}")
                            st.write(f"**Precondition:** {s.get('precondition', 'None')}")
                            st.write("**Steps:**")
                            for i, step in enumerate(s.get("steps", []), 1):
                                st.write(f"{i}. {step}")
                            st.write(f"**Assertion:** {s.get('assertion', '')}")

            # ── Code ─────────────────────────────────────────────────────────
            with tab_code:
                code = final_state.get("generated_code", "")
                if not code:
                    st.info("No code generated.")
                else:
                    st.download_button(
                        "⬇  Download test file",
                        data=code,
                        file_name="testpilot_generated.py",
                        mime="text/x-python",
                        use_container_width=True,
                    )
                    st.code(code, language="python")

            # ── Results ──────────────────────────────────────────────────────
            with tab_results:
                results = final_state.get("execution_results", {})
                summary = final_state.get("report_summary", "")

                if not results:
                    st.info("No results yet.")
                else:
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Passed",   results.get("passed",   0))
                    m2.metric("Failed",   results.get("failed",   0),
                              delta=f"-{results['failed']}" if results.get("failed") else None,
                              delta_color="inverse")
                    m3.metric("Duration", results.get("duration", ""))

                    st.divider()

                    for test in results.get("test_details", []):
                        if test["status"] == "PASSED":
                            st.success(f"✓  {test['name']}")
                        else:
                            st.error(f"✗  {test['name']}")
                            if test.get("message"):
                                st.caption(f"→ {test['message'][:300]}")

                    if summary:
                        st.divider()
                        st.subheader("Report")
                        st.write(summary)

                    with st.expander("Raw pytest output"):
                        st.code(results.get("raw_stdout", ""), language="text")