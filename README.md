# Vendor security agent

An AI agent that checks a vendor's security report against a company's requirements and writes an assessment, with evidence for each finding.

**[Try it live](https://rodbridges.web.app)**: press "Run the agent" and watch each step.

The agent can't use a tool on its own. Every call goes through Eric AI, a separate system I built that allows or denies it. Here I removed access to one tool while the agent was working:

![A recorded run. Eric AI denies the company requirements search, and the agent stops without writing a report.](docs/images/denied-run.png)

## How it works

1. The agent asks Eric AI which tools its department may use.
2. The model chooses a search. Eric AI checks permission again, runs the tool and returns the result.
3. The code checks that both searches worked: the vendor's documents and the company's requirements. If not, the run stops with no report.
4. The model marks each requirement Supported, Not supported or Cannot be determined.

## Where to look

| File | What it does |
|---|---|
| [`vendor_security_assessment.py`](backend/app/agents/vendor_security_assessment.py) | The agent: its loop, its limits and the evidence check |
| [`clients/eric.py`](backend/app/clients/eric.py) | Calls to Eric AI, and how each failure is handled |
| [`mcp/server.py`](backend/app/mcp/server.py) | The two search tools, offered over MCP |
| [`live_demo.py`](backend/app/live_demo.py) | The public Run button: 3 runs per visitor and 20 in total per day |
| [`compare_prompts.py`](backend/demo/compare_prompts.py) and [`scorer.py`](backend/demo/scorer.py) | Scores two versions of the report prompt |

The project also has a second, simpler assessment that reviews a proposed use of AI with one model call. The design notes are in [`docs/architecture`](docs/architecture/investigation-platform.md).

## Keeping the agent in check

- It gets at most 10 tool calls, and exact repeats are skipped.
- If Eric AI can't be reached, a tool call is tried up to three times. A timeout isn't retried, because the tool may already have run.
- It doesn't write a report from half the evidence.

## Measuring the prompt

I scored two versions of the report prompt against known right answers, with 10 runs each. The one I kept got 55 of 60 statuses right, and the earlier one got 52. Every miss said "Not supported" instead of "Cannot be determined", never a false "Supported".

The scores come from one made-up vendor, so testing more vendors is next.

## Built with

Python, FastAPI, LangGraph, OpenAI models, PostgreSQL with pgvector, MCP, Docker, Google Cloud Run and GitHub Actions. The page is plain HTML, CSS and JavaScript.

## Running the tests

You need Docker and [uv](https://docs.astral.sh/uv/). The tests use stand-ins for OpenAI and Eric AI, so they don't need any keys.

```bash
docker run -d --name agent-test-db -p 5432:5432 \
  -e POSTGRES_USER=test_user -e POSTGRES_PASSWORD=test_password \
  -e POSTGRES_DB=test_database pgvector/pgvector:pg16

cd backend
export TEST_DATABASE_URL=postgresql://test_user:test_password@localhost:5432/test_database
export DATABASE_URL=$TEST_DATABASE_URL MIGRATION_DATABASE_URL=$TEST_DATABASE_URL
uv sync
uv run alembic upgrade head
uv run pytest
```

Running the whole agent also needs Eric AI, which isn't public.

## About this repository

This is a copy of the private repository that runs the live app, without its earlier history. The vendor, Acme Analytics, and its documents are made up.

I designed the architecture and built the agent, with some guidance from AI coding tools. I wrote its safety logic myself: the tool-call limit, the retries, the evidence check and the repeat check. I also wrote the scorer. AI tools generated the website, most of the tests, and supporting code such as the demo scripts and the Run button.

[Rod Bridges on LinkedIn](https://www.linkedin.com/in/rod-bridges-nyc/)
