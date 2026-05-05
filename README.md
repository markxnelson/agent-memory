# Oracle AI Agent Memory Demo

This repository is a standalone Python example for using
[`oracleagentmemory`](https://pypi.org/project/oracleagentmemory/) with the
OpenAI SDK and a local Oracle Database Free container.

The demo shows how agent memory can combine several Oracle Database capabilities:

- **Facts:** durable memories plus relational customer/device/case records.
- **Relationships:** Oracle SQL Property Graph / `GRAPH_TABLE` paths.
- **Context:** threads, messages, summaries, and context cards.
- **State:** JSON support-case state.
- **Similarity:** Oracle vector search through Agent Memory record chunks.
- **Scoped access:** user, agent, and thread memory boundaries.

## Prerequisites

- Python 3.10 or newer
- Docker
- [`uv`](https://docs.astral.sh/uv/)
- An OpenAI API key

The demo uses `gvenzl/oracle-free:23.26.1-slim-faststart` by default. That is the
local Oracle Database Free 23ai/23c substrate for Oracle AI Agent Memory 26.4.x.
The container is configured with a dedicated demo application user so the
managed Agent Memory schema is not created in the `SYSTEM` tablespace.

## Quickstart

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY.
uv sync
uv run agent-memory-demo run
```

The `run` command starts an Oracle container, creates demo schema objects,
seeds deterministic data, runs a scripted support conversation, shows memory
tool usage, prints the final assistant answer, and includes a database
inspection report before the container is torn down.

## Commands

```bash
uv run agent-memory-demo run
```

Runs the full scripted demo.

```bash
uv run agent-memory-demo interactive
```

Starts an interactive memory-enabled assistant using the same command-scoped
Oracle container lifecycle. The command seeds the same companion demo data and
stores your turns in a scoped Agent Memory thread.

```bash
uv run agent-memory-demo inspect-db
```

Starts a fresh Oracle container, seeds deterministic demo data, and prints row
counts, JSON case state, and graph relationship paths.

```bash
uv run agent-memory-demo reset-db
```

Exercises the destructive companion-schema reset path inside a command-scoped
container.

## Configuration

Copy `.env.example` to `.env` and set `OPENAI_API_KEY`.

Important defaults:

- `OPENAI_MODEL=gpt-5-mini`
- `OPENAI_EMBEDDING_MODEL=text-embedding-3-small`
- `OPENAI_MEMORY_LLM_MODEL=gpt-5-mini`
- `ORACLE_FREE_IMAGE=gvenzl/oracle-free:23.26.1-slim-faststart`
- `ORACLE_MEMORY_TABLE_PREFIX=OAM_DEMO_`
- `ORACLE_APP_TABLE_PREFIX=OAM_DEMO_APP_`

The OpenAI SDK drives the assistant tool-calling loop. Oracle Agent Memory uses
LiteLLM-compatible `Embedder` and `Llm` adapters configured from the same
environment.

## What To Look For

The scripted demo intentionally makes memory behavior visible:

- Thread 1 stores a support conversation containing durable facts.
- The demo prints `Checking for auto-extracted memories...`.
- An explicit durable memory records Alex's router and contact preferences.
- Thread 2 retrieves earlier context for a follow-up support issue.
- Tool calls search memory, save memory, inspect graph relationships, update
  JSON state, and inspect database tables.
- The inspection report shows managed Agent Memory tables and app-owned
  companion tables, including JSON case state and graph vertex/edge tables.

## Troubleshooting

- **Missing OpenAI key:** copy `.env.example` to `.env` and set
  `OPENAI_API_KEY`.
- **Docker unavailable:** start Docker and rerun the command.
- **Missing testcontainers Oracle support:** run `uv sync`; the project depends
  on `testcontainers[oracle]`.
- **Slow Oracle startup:** keep the default `slim-faststart` image, or set
  `ORACLE_FREE_IMAGE` to another `gvenzl/oracle-free` faststart tag.
- **Image unavailable:** set `ORACLE_FREE_IMAGE` to a reachable Oracle Free
  image tag.
- **Schema reset concerns:** all app-owned objects use the `OAM_DEMO_APP_`
  prefix, and managed Agent Memory objects use `OAM_DEMO_`.

## Development

Run the local test suite:

```bash
uv run python -m unittest discover tests
```

Most tests use fakes and do not start Docker or call OpenAI.
