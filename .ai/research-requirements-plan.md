# Oracle AI Agent Memory Example: Research And Requirements Plan

Date: 2026-05-04

## 1. Purpose And Success Criteria

This repository should become a standalone Python example application that demonstrates Oracle AI Agent Memory through the `oracleagentmemory` package, the OpenAI Python SDK, `uv`, and a local Oracle database started with `testcontainers-python`.

Phase 1 is limited to research and requirements. It must not add production application code. The implementation phase should start only after this document has been reviewed.

Success criteria for the future application:

- A developer can clone the repository, provide Python plus required credentials, and run the demo with `uv` without installing Oracle Database manually.
- The demo starts a local Oracle database container through `testcontainers-python`.
- The app creates or verifies the Oracle AI Agent Memory managed schema at startup.
- The app uses the OpenAI SDK directly for the agent interaction loop.
- The app shows messages, durable memories, scoped retrieval, summaries/context cards, and database persistence.
- The app includes a database-inspection path so users can see how memory records are manifested in Oracle.

## 2. Source Map

Primary sources reviewed on 2026-05-04:

| Area | Source | Findings To Carry Forward |
| --- | --- | --- |
| `oracleagentmemory` package | <https://pypi.org/project/oracleagentmemory/> | Current package is `oracleagentmemory` 26.4.0, released 2026-04-30, Python `>=3.10`, license `Apache-2.0 OR UPL-1.0`, dependencies include `oracledb`, `pydantic`, `litellm`, `numpy`, and `cryptography`. |
| Oracle AI Agent Memory product | <https://www.oracle.com/database/ai-agent-memory/> | Product value proposition centers on persistent agent memory, context/state, relationships, similarity search, and governance inside Oracle AI Database. |
| Oracle AI Agent Memory architecture blog | <https://blogs.oracle.com/developers/oracle-ai-agent-memory-a-governed-unified-memory-core-for-enterprise-ai-agents> | Oracle describes working, semantic, episodic, and procedural memory over one Oracle AI Database substrate, with vector search, relational query, graph traversal, and JSON storage. |
| Oracle unified memory workflow blog | <https://blogs.oracle.com/developers/unified-memory-core-for-ai-agents> | Oracle shows practical episodic, lexical/vector, metadata, and graph-aware retrieval patterns with JSON, Oracle Text/vector search, `GRAPH_TABLE`, lifecycle, and tenant-aware security. |
| Oracle local DB docs | <https://docs.oracle.com/en/database/oracle/agent-memory/26.4/agmea/run-locally.html> | Oracle docs show local startup with `container-registry.oracle.com/database/free:latest-lite` and the default Free DB service/user flow. |
| Oracle store/search docs | <https://docs.oracle.com/en/database/oracle/agent-memory/26.4/agmea/store-search.html> | The docs show creating `OracleAgentMemory`, adding thread messages, adding explicit memories, and searching with `SearchScope`. |
| OpenAI function calling | <https://platform.openai.com/docs/guides/function-calling?api-mode=responses&lang=python> | The OpenAI Responses API supports function tools, structured JSON arguments, and a tool-call loop suitable for memory search/write operations. |
| OpenAI Agents SDK sessions | <https://openai.github.io/openai-agents-python/sessions/> | Agents SDK Sessions provide conversation-history memory across runs and are the closest OpenAI SDK analogue to Oracle short-term thread memory. |
| OpenAI Agents SDK sandbox memory | <https://openai.github.io/openai-agents-python/sandbox/memory/> | Sandbox-agent memory is beta and stores distilled lessons/preferences in sandbox files; treat it as a comparison point, not the primary app backend. |
| OpenAI retrieval/file search | <https://platform.openai.com/docs/guides/retrieval> and <https://platform.openai.com/docs/guides/tools-file-search/> | OpenAI vector stores and file search provide hosted RAG/vector retrieval; the Oracle demo should implement the same retrieval style through Oracle-backed memory/vector search. |
| OpenAI models | <https://platform.openai.com/docs/models/gpt-5-mini> | Verified default chat model: `gpt-5-mini`, a faster and cost-efficient GPT-5 model that supports Responses API, function calling, and structured outputs. |
| OpenAI embeddings | <https://platform.openai.com/docs/guides/embeddings> | Embeddings should use OpenAI embedding models through a configurable model name. Default should be inexpensive and overridable. |
| LiteLLM OpenAI provider | <https://docs.litellm.ai/docs/providers/openai> and <https://docs.litellm.ai/docs/embedding/supported_embedding> | LiteLLM uses `OPENAI_API_KEY` from the environment, supports OpenAI chat and embedding calls, and can call `text-embedding-3-small` directly for embeddings. |
| uv project management | <https://docs.astral.sh/uv/concepts/projects/dependencies/> and <https://docs.astral.sh/uv/guides/projects/> | Use `pyproject.toml`, `uv sync`, and `uv run` as the dependency and command workflow. |
| testcontainers Oracle Free module | <https://testcontainers-python.readthedocs.io/en/latest/modules/oracle-free/README.html> | `OracleDbContainer` starts Oracle Free and defaults to `gvenzl/oracle-free:slim`; the image can be overridden explicitly. |
| `gvenzl/oracle-free` tags | Docker Hub API, <https://hub.docker.com/v2/repositories/gvenzl/oracle-free/tags?page_size=100> and page 2 | Current tag list contains `23.26.1`, `23.26.1-slim`, `23.26.1-faststart`, etc. No tag containing `ai` was found. |
| Library wheel inspection | Downloaded `oracleagentmemory-26.4.0-cp311-none-any.whl` from PyPI | Managed schema base objects observed in bytecode strings: `oracleagentmemory_schema_meta`, `thread`, `actor_profile`, `message`, `memory`, and `record_chunks`. Treat these as implementation evidence, not stable public API. |

## 3. Research Findings

### Oracle AI Agent Memory Capabilities

The example should demonstrate these library capabilities:

- `OracleAgentMemory` as the primary memory client backed by an Oracle DB connection or connection pool.
- `create_thread()` and `get_thread()` for conversation/task continuity.
- `thread.add_messages()` for persisting raw conversation messages and enabling automatic memory extraction when an LLM is configured.
- `thread.add_memory()` and `memory.add_memory()` for explicit durable memories.
- `memory.search()` and `thread.search()` with `SearchScope` for scoped retrieval by `user_id`, `agent_id`, and `thread_id`.
- `thread.get_context_card()` for prompt-ready short-term context containing summaries, relevant durable records, retrieval topics, and recent messages.
- `thread.get_summary()` for a compact summary of a thread.
- `add_user()` and `add_agent()` for profile records.
- `SchemaPolicy.CREATE_IF_NECESSARY` for demo startup and `SchemaPolicy.RECREATE` only for an explicit reset command.

Important behavior to show in the demo:

- Client-level search requires explicit user scoping.
- Thread search defaults to exact user/agent scoping and broad thread matching, so it may return relevant records from other threads for the same user/agent.
- Exact thread matching should be demonstrated as a contrast case.
- Automatic extraction requires an LLM unless `extract_memories=False` is configured.
- The database stores raw messages, explicit/derived memories, actor profiles, threads, and vector chunks.

### Memory Styles And Oracle Storage Capabilities

The demo should intentionally showcase multiple memory styles, not just chat history. Use Oracle AI Agent Memory for the agent memory layer and add a small companion business schema when the managed memory schema does not expose a capability directly enough for inspection.

| Product Memory Style | Agent-Memory Category | Oracle Storage Capability To Highlight | Demo Evidence |
| --- | --- | --- | --- |
| Facts | Semantic memory | Relational columns plus durable memory rows; optional JSON metadata for fact provenance | User/device facts stored as durable memories and inspectable rows linked by `user_id`, `agent_id`, and `thread_id`. |
| Relationships | Semantic/relationship memory | Oracle SQL Property Graph / `GRAPH_TABLE` over app-owned graph data | Customer, device, support case, policy, and prior-resolution nodes/edges can be traversed to explain why a prior case is relevant. |
| Context | Working/episodic memory | Thread/message tables, summaries, context cards, and JSON metadata | Conversation history is compacted into context cards and reopened across sessions. |
| State | Working memory | JSON state payloads plus relational identifiers | Open case status, next action, escalation flag, and collected troubleshooting data are persisted and updated. |
| Similarity | Retrieval/RAG memory | Oracle vector storage/indexes through Agent Memory record chunks | A semantically similar prior case is retrieved without exact keyword overlap. |
| Governed access | Scoped memory | Relational scope fields and query filters | User/agent/thread scoping prevents cross-user memory leakage. |

OpenAI memory concepts should be represented as comparison points:

- **Session memory:** use Oracle threads/context cards to demonstrate conversation-history memory similar to OpenAI Agents SDK Sessions.
- **Long-term memory:** use durable facts, preferences, outcomes, and learned support rules in Oracle, instead of an OpenAI-hosted memory store.
- **Retrieval/RAG memory:** use Oracle vector search for policy snippets and similar cases; do not use OpenAI hosted vector stores by default, because the app is meant to show Oracle as the unified backend.
- **Sandbox memory:** document as an optional conceptual analogue for learned procedural lessons, but keep it out of the default app because sandbox memory is beta and file-backed.

### OpenAI Integration Recommendation

Use the OpenAI Python SDK directly for the agent loop, not an agent framework. The app should call the Responses API with function tools and execute tool calls locally. The plan should reference the Agents SDK memory taxonomy for comparison, but the default implementation should keep Oracle AI Agent Memory as the system of record. `oracleagentmemory` does not need to call the Responses API itself; its `Llm` and `Embedder` adapters use LiteLLM-compatible model calls separately from the app's OpenAI tool-calling loop.

Required tools for the demo agent:

- `search_memory(query, user_id, agent_id, thread_id=None, exact_thread_match=False, record_types=None, max_results=5)`
- `save_memory(content, user_id, agent_id, thread_id=None, memory_id=None)`
- `get_context(thread_id)`
- `update_case_state(case_id, state_patch)`
- `find_related_case(case_id_or_query, user_id, max_results=5)`
- `explain_relationships(case_id)`
- `inspect_memory_tables()`

OpenAI model defaults:

- `OPENAI_MODEL`: default to `gpt-5-mini`, with clear override support. This is verified in the OpenAI model docs and avoids relying on an unverified model string.
- `OPENAI_EMBEDDING_MODEL`: default to `text-embedding-3-small`, with clear override support.
- `OPENAI_MEMORY_LLM_MODEL`: default to the same value as `OPENAI_MODEL`, unless the implementation finds a reason to separate extraction/summarization from chat.

The Oracle memory library uses LiteLLM-compatible `Embedder` and `Llm` adapters. The example should still make the main agent loop visibly OpenAI-native by using the OpenAI SDK for tool calling.

Required Oracle memory configuration sketch:

```python
import os

from oracleagentmemory.core import OracleAgentMemory
from oracleagentmemory.core.dbschemapolicy import SchemaPolicy
from oracleagentmemory.core.embedders.embedder import Embedder
from oracleagentmemory.core.llms.llm import Llm

memory = OracleAgentMemory(
    connection=db_pool,
    embedder=Embedder(model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")),
    llm=Llm(model=os.getenv("OPENAI_MEMORY_LLM_MODEL", os.getenv("OPENAI_MODEL", "gpt-5-mini"))),
    schema_policy=SchemaPolicy.CREATE_IF_NECESSARY,
    table_name_prefix=os.getenv("ORACLE_MEMORY_TABLE_PREFIX", "OAM_DEMO_"),
)
```

Credential handling requirement:

- `OPENAI_API_KEY` must be loaded into the process environment before constructing `Embedder`, `Llm`, or the OpenAI SDK client.
- Do not prefix the default OpenAI model names with `openai/` for direct LiteLLM/OpenAI usage. Reserve `openai/...` prefixes for custom OpenAI-compatible endpoint routing if needed later.

### Oracle Container Resolution

The README asks for "the latest available 26ai version of the gvenzl container image." Resolve this definitively:

- `oracleagentmemory` 26.4.x is the Agent Memory product/library version.
- `gvenzl/oracle-free:23.26.1-*` is the Oracle Database Free 23ai/23c container line that provides the local Oracle database substrate for Agent Memory.
- There is no separate `gvenzl/oracle-free` tag containing `26ai`; do not block implementation waiting for one.

Current verified `gvenzl/oracle-free` tags include:

- `gvenzl/oracle-free:23.26.1-slim-faststart`
- `gvenzl/oracle-free:23.26.1-slim`
- `gvenzl/oracle-free:23.26.1`
- `gvenzl/oracle-free:23.26.1-faststart`

Requirement for implementation:

- Default image: `gvenzl/oracle-free:23.26.1-slim-faststart`.
- Provide an override via `ORACLE_FREE_IMAGE`.
- Document that `faststart` is preferred for the runnable demo because it materially improves first-run startup experience compared with non-faststart Oracle Free images.
- The resolved default satisfies the README intent: it uses the latest verified `gvenzl` Oracle Database Free 23ai/23c image line as the local database substrate for Oracle AI Agent Memory 26.4.x.

## 4. Demo Requirements

### Scenario

Use a customer-support assistant scenario with a small field-service flavor. It is concrete enough to show memory without requiring domain-specific credentials or external systems, and it naturally exercises facts, relationships, context, state, and similarity.

Demo entities:

- User: `user_alex`
- Agent: `support_agent`
- Customer account: `acct_river_house`
- Device: `router_rx_1942`
- Case 1: prior Wi-Fi dropout issue
- Case 2: later connectivity issue with similar symptoms
- Thread 1: onboarding/support-preferences and initial support conversation
- Thread 2: later support follow-up conversation

Memory examples:

- User preference: Alex prefers concise answers and morning calls.
- Durable fact: Alex owns a Model X router, serial `RX-1942`.
- Case state: Alex has an unresolved Wi-Fi dropout issue.
- Agent guideline: The support agent should ask for router firmware version before escalation.
- Relationship/context: The router issue is associated with Alex's home office network.
- Similarity: Case 2 resembles Case 1 even when Alex describes it with different words.

Companion business data to seed:

- Relational rows for customer, device, support case, and support policy identifiers.
- JSON state for each case, including status, collected observations, next action, and escalation fields.
- Graph vertex/edge data linking user -> account -> device -> case -> policy/resolution, exposed through Oracle SQL Property Graph / `GRAPH_TABLE`.
- Short support-policy snippets and prior-case summaries that can be embedded by Oracle Agent Memory for vector/similarity search.

The requirements for the companion schema should stay small and inspectable. It exists to make database capabilities visible; the Oracle AI Agent Memory managed schema remains the authoritative memory substrate for agent history, durable memories, scopes, summaries, and vector chunks.

### User-Facing Commands

The future CLI should expose these commands:

- `uv run agent-memory-demo run`  
  Starts Oracle through testcontainers, initializes schema if needed, runs the full scripted demo, and prints each conversation turn, tool call, memory result, and final answer.

- `uv run agent-memory-demo interactive`  
  Starts the same environment and lets a user chat with the memory-enabled assistant.

- `uv run agent-memory-demo inspect-db`  
  Starts a fresh demo container, seeds deterministic demo data, and prints managed table names, row counts, sample memory records, companion app records, JSON state, relationship traversal output, and vector-chunk counts.

- `uv run agent-memory-demo reset-db`  
  Starts a command-scoped container and exercises the destructive reset path by recreating only the demo memory schema/tables using the configured prefixes. This command must warn that it is destructive.

Container lifecycle decision:

- Use command-scoped testcontainers by default.
- Each CLI command starts its own Oracle container and tears it down when the command exits.
- The `run` command must include the inspection output before teardown so users do not need a second process to see persisted rows.
- The `inspect-db` command is standalone: it starts a fresh container, applies the same deterministic seed data, prints the inspection report, and tears down.
- Do not add `start`/`stop` lifecycle commands in phase 2. They can be considered later if the demo needs long-lived external database state.

### Required Environment Variables

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | Yes | None | OpenAI SDK and memory LLM/embedder access. |
| `OPENAI_MODEL` | No | `gpt-5-mini` | Main Responses API model. |
| `OPENAI_EMBEDDING_MODEL` | No | `text-embedding-3-small` | Embedding model for memory retrieval. |
| `OPENAI_MEMORY_LLM_MODEL` | No | `OPENAI_MODEL` | LLM used by memory extraction/context summaries. |
| `ORACLE_FREE_IMAGE` | No | `gvenzl/oracle-free:23.26.1-slim-faststart` | Container image override. |
| `ORACLE_MEMORY_TABLE_PREFIX` | No | `OAM_DEMO_` | Prefix for managed memory tables/indexes. |
| `ORACLE_APP_TABLE_PREFIX` | No | `OAM_DEMO_APP_` | Prefix for app-owned companion showcase tables. |
| `AGENT_MEMORY_LOG_LEVEL` | No | `INFO` | Demo logging verbosity. |

The implementation must include `.env.example` with every variable above, sensible defaults, and short comments. Required content:

```bash
OPENAI_API_KEY=sk-...  # Required: create one at platform.openai.com/api-keys
OPENAI_MODEL=gpt-5-mini  # Default chat/tool-calling model
OPENAI_EMBEDDING_MODEL=text-embedding-3-small  # Default embedding model
OPENAI_MEMORY_LLM_MODEL=gpt-5-mini  # Optional: model used by Agent Memory extraction/summaries
ORACLE_FREE_IMAGE=gvenzl/oracle-free:23.26.1-slim-faststart  # Fast local Oracle Free image
ORACLE_MEMORY_TABLE_PREFIX=OAM_DEMO_  # Managed Oracle Agent Memory object prefix
ORACLE_APP_TABLE_PREFIX=OAM_DEMO_APP_  # App-owned companion showcase table prefix
AGENT_MEMORY_LOG_LEVEL=INFO  # DEBUG, INFO, WARNING, ERROR
```

### Database Requirements

- Use `testcontainers.oracle_free.OracleDbContainer`.
- Pass the explicit image from `ORACLE_FREE_IMAGE`.
- Create an `oracledb` connection pool for the app.
- Initialize the managed schema with `SchemaPolicy.CREATE_IF_NECESSARY` and table prefix `OAM_DEMO_`.
- Use `SchemaPolicy.RECREATE` only in `reset-db`.
- Use deterministic IDs in the scripted demo so inspection and tests can assert exact records.
- Create app-owned companion tables with `ORACLE_APP_TABLE_PREFIX`; do not put app tables under the managed Agent Memory prefix.

Expected inspection queries:

```sql
SELECT table_name
FROM user_tables
WHERE table_name LIKE 'OAM_DEMO_%'
   OR table_name LIKE 'OAM_DEMO_APP_%'
ORDER BY table_name;
```

```sql
SELECT COUNT(*) FROM OAM_DEMO_THREAD;
SELECT COUNT(*) FROM OAM_DEMO_ACTOR_PROFILE;
SELECT COUNT(*) FROM OAM_DEMO_MESSAGE;
SELECT COUNT(*) FROM OAM_DEMO_MEMORY;
SELECT COUNT(*) FROM OAM_DEMO_RECORD_CHUNKS;
SELECT COUNT(*) FROM OAM_DEMO_APP_CASE;
SELECT COUNT(*) FROM OAM_DEMO_APP_GRAPH_VERTEX;
SELECT COUNT(*) FROM OAM_DEMO_APP_GRAPH_EDGE;
```

The implementation must treat exact column/table names as verified against the installed library version, because these are managed internals rather than a public app schema.

## 5. Capability Matrix

| Capability | Library API | Demo Step | Oracle DB Evidence | Acceptance Check |
| --- | --- | --- | --- | --- |
| Raw conversation memory | `thread.add_messages()` | First support conversation | Rows in `OAM_DEMO_MESSAGE` | Messages can be listed and reloaded by thread. |
| Explicit durable memory | `thread.add_memory()` / `memory.add_memory()` | Store user preference and router fact | Rows in `OAM_DEMO_MEMORY` with `memory_type='memory'` | Search returns the explicit memory. |
| Automatic extraction | `OracleAgentMemory(..., llm=...)` plus `thread.add_messages()` | Add a conversation containing durable facts | Rows in `OAM_DEMO_MEMORY` derived from messages | Second conversation retrieves extracted facts without restating them. |
| User profile | `memory.add_user()` | Create `user_alex` profile | Row in `OAM_DEMO_ACTOR_PROFILE` | Profile appears in scoped search/context output. |
| Agent profile/guideline | `memory.add_agent()` and/or explicit memory scoped to `agent_id` | Create support-agent behavior guidance | Row in actor profile or memory table | Context card includes the guidance for the support agent. |
| Relational facts | Companion schema plus durable memories | Link Alex, account, router, and cases by stable IDs | `OAM_DEMO_APP_CUSTOMER`, `OAM_DEMO_APP_DEVICE`, `OAM_DEMO_APP_CASE`, plus scoped memory rows | The app can show exact DB facts alongside natural-language memories. |
| JSON state | Companion case-state payloads and memory metadata | Update case status and next action | `OAM_DEMO_APP_CASE.state_json` plus memory metadata | The assistant resumes the workflow from stored state. |
| Relationships/graph | Oracle SQL Property Graph / `GRAPH_TABLE` over companion graph data | Explain why a prior case or policy applies | `OAM_DEMO_APP_GRAPH_VERTEX`, `OAM_DEMO_APP_GRAPH_EDGE`, and `GRAPH_TABLE` traversal output | The assistant cites the connected account/device/case path. |
| Scoped retrieval | `memory.search(..., scope=SearchScope(...))` | Search as `user_alex` and as another user | Same data, different scope filters | Other user cannot see Alex-scoped memories. |
| Thread continuity | `memory.get_thread()` | Reopen Thread 1 from a new client/session | Existing `OAM_DEMO_THREAD` row | Reopened thread returns previous messages/context. |
| Cross-thread relevance | `thread.search(exact_thread_match=False)` | Thread 2 asks about prior router issue | Same user/agent, different thread records | Thread 2 retrieves relevant Thread 1 memory. |
| Exact thread isolation | `thread.search(exact_thread_match=True)` | Repeat search constrained to current thread | Query excludes other thread records | Prior thread memory is absent. |
| Context compression | `thread.get_context_card()` / `thread.get_summary()` | Generate prompt-ready context after several messages | Summary/context stored or produced from persisted records | Output contains summary, relevant records, and recent messages without full transcript. |
| Vector similarity | `memory.search()` | Query semantically related but not exact text | Rows in `OAM_DEMO_RECORD_CHUNKS` | Semantic query returns relevant memory with score/distance. |
| RAG-style retrieval | Oracle memory/vector search over policy snippets | Ask for the correct troubleshooting policy | Vector chunks plus policy metadata | The assistant retrieves the relevant policy without using OpenAI hosted file search. |

## 6. Test And Acceptance Plan

### Fresh Clone Path

- `uv sync` installs dependencies from `pyproject.toml`.
- `uv run agent-memory-demo run` starts the container, initializes schema, runs the scripted demo, and exits successfully.
- No local Oracle installation is required.

### Persistence Path

- Within one command-scoped container, create a memory client and Thread 1.
- Add messages and explicit memory.
- Close/recreate the client or connection pool while keeping the container alive.
- Reopen the thread by deterministic ID.
- Assert previous messages and memories are still retrievable.

### OpenAI Tool Path

- Run the assistant with tools registered through the Responses API.
- Prompt should force at least one `search_memory` call and one `save_memory` call.
- The final model response must use the returned memory result.
- Tool-call arguments must be logged in readable form.

### Automatic Extraction Path

- The scripted demo must include a conversation turn with durable facts, for example: "My Model X router RX-1942 keeps dropping Wi-Fi in the home office, and I prefer concise updates before 10 AM."
- After `thread.add_messages()`, print `Checking for auto-extracted memories...`.
- Query `OAM_DEMO_MEMORY` and `memory.search(scope=SearchScope(user_id='user_alex'))`.
- Print any newly extracted memories separately from explicit memories so users can see what the library inferred.
- If extraction produces no rows, the demo must call that out and continue with explicit durable memories rather than silently pretending extraction happened.

### Scope Path

- Store Alex-scoped memory.
- Search with `SearchScope(user_id='user_alex')` and assert the memory is returned.
- Search with `SearchScope(user_id='user_blair')` and assert the memory is not returned.
- Search with exact thread matching enabled and disabled to demonstrate the difference.

### Database Visibility Path

- `inspect-db` prints managed table names and row counts.
- It prints representative records from thread, actor profile, message, and memory tables.
- It prints companion business rows for customer, device, case state, graph vertices/edges, and policy snippets.
- It prints the count of vector chunks without dumping embeddings.
- It shows one relationship traversal result and one JSON state extraction result.

### Failure Paths

- Missing `OPENAI_API_KEY`: fail before starting the long-running container and print a concise setup message.
- Docker unavailable: fail with a Docker/testcontainers diagnostic and do not obscure the original exception.
- Image unavailable: print the configured image and explain the `ORACLE_FREE_IMAGE` override.
- Database startup timeout: print the image, wait timeout, and a hint to try a `faststart` tag.
- Schema mismatch: explain `reset-db` and make clear that it is destructive.

## 7. Implementation Standards For The Next Phase

- Python package baseline: `>=3.10`, matching `oracleagentmemory`.
- Dependency manager: `uv`.
- Style: PEP 8, type hints for public functions, small modules, no hidden global clients.
- Recommended project dependencies: `oracleagentmemory`, `openai`, `oracledb`, `testcontainers[oracle-free]`, `python-dotenv`, and a CLI helper such as `typer` if the implementation prefers structured commands.
- Tests should use `pytest`; unit tests should avoid real OpenAI calls by stubbing the OpenAI client and memory adapters.
- Integration tests that start Oracle or call OpenAI should be opt-in through environment markers.
- Companion schema objects should be prefixed with `OAM_DEMO_APP_` to distinguish app-owned showcase data from Oracle Agent Memory managed objects.
- Both scripted and interactive modes are in scope for phase 2. Scripted mode is the acceptance-critical path; interactive mode may reuse the same agent loop and command-scoped container lifecycle.

Required project layout:

```text
pyproject.toml
.env.example
README.md
src/
  agent_memory_demo/
    __init__.py
    cli.py          # Typer app with run, interactive, inspect-db, reset-db
    config.py       # environment loading and validation
    container.py    # testcontainers lifecycle and connection details
    memory.py       # OracleAgentMemory, Embedder, Llm, schema setup
    agent.py        # OpenAI Responses API tool-calling loop
    tools.py        # search/save/context/state/relationship tool handlers
    seed.py         # deterministic memory and companion-schema seed data
    schema.py       # app-owned companion DDL and reset helpers
    inspect.py      # DB inspection and printable reports
tests/
  test_*.py
```

Required `pyproject.toml` entry point:

```toml
[project.scripts]
agent-memory-demo = "agent_memory_demo.cli:app"
```

### README Requirements

The implementation phase must update `README.md` with:

- Project purpose and the memory/storage styles demonstrated.
- Prerequisites: Python `>=3.10`, Docker, `uv`, and an OpenAI API key.
- Three-step quickstart: copy `.env.example` to `.env`, set `OPENAI_API_KEY`, run `uv sync`, then `uv run agent-memory-demo run`.
- Command reference for `run`, `interactive`, `inspect-db`, and `reset-db`.
- Expected output summary, including auto-extracted memories, scoped search, context card, JSON state, relationship traversal, and vector similarity.
- Container lifecycle note explaining command-scoped containers and why `run` includes inspection before teardown.
- Troubleshooting for missing Docker, missing OpenAI key, slow Oracle startup, and image override.

## 8. Open Review Items

No open review items remain.

The graph demonstration is locked to Oracle SQL Property Graph / `GRAPH_TABLE` for the runnable phase 2 demo. The implementation must create app-owned graph vertex/edge data, expose it through the Oracle graph feature, and run a `GRAPH_TABLE` traversal that explains paths such as `user -> account -> device -> case -> policy`.
