# TestPilot AI 🧪

Generate and execute complete Playwright test suites from a URL or plain-English feature description.
Paste in a URL, click Run — get back working pytest code, execution results, and a plain-English report.

## Demo

> Add a screen capture GIF here: record a 60-second run from URL input → generated code → test results

## Architecture

```mermaid
flowchart TD
    Input([URL or User Story]) --> Analyzer

    subgraph pipeline [LangGraph Pipeline]
        Analyzer[🔍 Analyzer\nScrapes DOM or extracts story structure]
        ScenGen[📋 Scenario Generator\nProduces 6–8 structured test scenarios]
        CodeWriter[✍️ Code Writer\nWrites Playwright Python pytest file]
        Executor[⚡ Executor\nRuns pytest via subprocess]
        Reporter[📊 Reporter\nPlain-English summary]

        Analyzer --> ScenGen
        ScenGen  --> CodeWriter
        CodeWriter --> Executor
        Executor -->|code error ≤ 2 retries| CodeWriter
        Executor -->|pass or fail| Reporter
    end

    Reporter --> Output([Streamlit UI + Allure Report])
```

The pipeline separates **scenario planning** from **code generation** — the LLM first produces
structured JSON describing what to test, then a second LLM call writes the code. This produces
significantly better test coverage than asking for code directly.

## Stack

| Layer | Technology |
|---|---|
| Agent orchestration | LangGraph (StateGraph + conditional routing) |
| LLM | Groq API — llama-3.3-70b-versatile (free tier) |
| Browser automation | Playwright Python (sync API, headless Chromium) |
| Test runner | pytest + allure-pytest |
| UI | Streamlit |
| Containerisation | Docker — `mcr.microsoft.com/playwright/python` base image |
| CI | GitHub Actions |

## Quickstart

```bash
git clone https://github.com/mindiya12/TestPilot-AI.git
cd TestPilot-AI/testpilot-ai

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt
playwright install --with-deps chromium

cp .env.example .env
# Add your Groq API key to .env: https://console.groq.com

streamlit run app.py
```

Open `http://localhost:8501`, paste a URL, click **Run TestPilot**.

### Docker

```bash
docker-compose up --build
```

## How it works

**Analyzer** — URL mode opens the page with headless Chromium and extracts all buttons,
inputs, forms, and links in a single JavaScript evaluation. User story mode calls the LLM
to extract the actor, action, expected outcome, and implicit validation rules.

**Scenario Generator** — takes the page context and produces 6–8 test scenarios in JSON
before any code is written. Explicitly prompts for diversity: happy path, negative cases,
boundary values, and edge cases.

**Code Writer** — converts the scenario JSON into a complete pytest file using the
Playwright sync API. Validates output with `ast.parse()` before returning. On syntax error,
retries once with the error appended as context.

**Executor** — writes generated code to `tmp/testpilot_generated.py` and runs
`pytest --alluredir=./allure-results -v` via subprocess. Distinguishes code errors
(syntax, import) from legitimate test failures and routes accordingly.

**Reporter** — converts raw pytest results into a plain-English summary explaining
what passed, what failed, and what the failures reveal about the application.

## Project structure
testpilot-ai/
├── src/
│   ├── agents/          # One file per agent
│   ├── graph/           # LangGraph StateGraph wiring
│   └── tools/           # Playwright page scraper utility
├── tests/               # Mocked unit tests for each agent
├── app.py               # Streamlit UI
├── Dockerfile
└── docker-compose.yml