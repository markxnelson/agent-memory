# Implementation Review — v2

Date: 2026-05-05  
Previous reviews: `implementation-review.md`, `library-demo-review.md`

---

## Overall Assessment

This is a substantial improvement over the original. Every high-priority gap from
the previous reviews has been addressed. The demo now explicitly calls and prints
output for all the major `oracleagentmemory` library APIs, the vector/RAG layer
is properly populated, scope isolation is demonstrated, and tool call activity is
visible at runtime. The library API coverage went from roughly 50% to full.

---

## What Was Fixed

### All High-Priority Issues Resolved

**Vector/RAG now populated.** `seed_memory_records()` in `seed.py` calls
`memory.add_memory()` for each entry in `demo_seed.json`, passing case summaries
and policy content into Oracle Agent Memory. `OAM_DEMO_RECORD_CHUNKS` will
contain real embedded rows. The `verify-memory` command (see below) gives a
standalone acceptance check that vector similarity retrieval actually works.

**`add_user()` now called.** `demo.py` line 81 calls `memory.add_user()` explicitly
with a labelled transcript line. The user actor profile row will be present in
`OAM_DEMO_ACTOR_PROFILE`.

**Scope isolation demonstrated.** Lines 197–206 of `demo.py` run a second
`search_memory` call scoped to `user_id="user_blair"` and print the result. The
`FakeMemory` in `test_demo.py` returns an empty list for `user_blair`, so this
is also tested at unit level.

**Thread continuity demonstrated.** `memory.get_thread(THREAD_1_ID)` is called
explicitly in the scripted demo (line 170) and the reopened thread is used for
the context card and summary calls.

**Tool call arguments and results are now visible.** The `tool_call_observer`
callback is wired through `agent.py` and `demo.py`. Each tool invocation during
the agent turn prints the tool name, compact JSON arguments, and a one-line
result summary. The agent loop is no longer a black box.

### All Medium-Priority Issues Resolved

**`get_context_card()` shown.** Called on the reopened Thread 1 with output
printed to the transcript (lines 208–213 of `demo.py`).

**`get_summary()` now used.** Called on the reopened Thread 1 and printed
(lines 215–217 of `demo.py`). This was absent from the codebase entirely before.

**Exact vs. broad thread matching compared.** `thread_2.search()` is called
twice in sequence — once with `exact_thread_match=False` and once with `True`
— with both results printed side by side (lines 173–195 of `demo.py`).

**`thread.search()` now called.** The demo calls `thread.search()` directly rather
than routing everything through the `memory.search()` wrapper.

**Scope context moved out of user message.** The agent turn user message is now
a realistic `"Video calls are unstable again. Is this related to my earlier
router issue?"`. Scope identifiers (`user_id`, `agent_id`, `thread_id`,
`case_id`) are injected via the `instructions` parameter, which is the correct
pattern.

**`SchemaPolicy.RECREATE` is now used.** `MemoryFactories` exposes
`recreate_policy` and `reset-db` passes it to `create_memory_client`. The
managed Agent Memory schema is now properly reset alongside the companion schema.

---

## What's New And Good

### `verify-memory` Command

A fifth CLI command that seeds memory records, runs graph traversal and vector
similarity search, and applies a deterministic acceptance check:

```python
if "case_wifi_dropout_001" in result_text:
    _write_event("progress", "Acceptance: PASS - similar prior router case was retrieved.")
    return
raise typer.Exit(code=4)
```

This is the right way to validate that vector search is functioning end-to-end
without needing to run the full agent loop. It is also useful as a CI smoke
test once a live Oracle container is available. Well done.

### Richer Seed Data

The seed JSON (`demo_seed.json`) now contains 3 customers, 4 devices, 8 cases,
4 policies, 22 graph vertices, 24 graph edges, and 6 memory records. Memories
span three users (`user_alex`, `user_priya`, `user_morgan`), making scope
isolation meaningful with real data. The graph now covers multiple accounts and
device types, making traversal output more informative.

Moving seed data to a JSON file is also a good engineering decision — it is
easy to inspect and extend without touching Python code.

### Coloured Terminal Output

`output.py` assigns ANSI colour categories to each line type (title, progress,
user, assistant, tool, db, memory). This makes the runtime transcript readable
at a glance and helps separate Oracle DB activity (blue) from memory operations
(cyan) from tool calls (yellow).

### Test Coverage For All New Behaviour

`test_demo.py` now asserts the presence of every new demo beat in the rendered
transcript: `add_user`, memory seeding, thread.search both variants, scope
isolation, get_thread, context card, summary, similarity search, and graph
paths. The `FakeMemory` now implements all the new APIs (`add_user`, `get_thread`,
`search` with scope awareness, `thread.search` with `exact_thread_match`
awareness).

---

## Library API Coverage — Updated

| Library API | Status |
|---|---|
| `OracleAgentMemory(...)` | ✅ Called with embedder, LLM, schema policy, table prefix |
| `memory.create_thread()` | ✅ |
| `thread.add_messages()` | ✅ |
| `thread.add_memory()` | ✅ |
| `memory.add_memory()` | ✅ Seed records + save_memory tool |
| `memory.add_agent()` | ✅ |
| `memory.add_user()` | ✅ Fixed |
| `memory.search()` with `SearchScope` | ✅ User-alex and user-blair scopes shown |
| `thread.search()` | ✅ Fixed — both exact and broad shown |
| `thread.get_context_card()` | ✅ Fixed |
| `thread.get_summary()` | ✅ Fixed |
| `memory.get_thread()` | ✅ Fixed — thread continuity demonstrated |
| `SchemaPolicy.CREATE_IF_NECESSARY` | ✅ |
| `SchemaPolicy.RECREATE` | ✅ Fixed |

---

## Remaining Issues

### 1. `inspect-db` Managed Table Counts Are Still Zero

`_inspect_db_command` seeds companion data but does not initialise the Oracle
Agent Memory schema or call `seed_memory_records`. The managed table rows
(`OAM_DEMO_THREAD`, `OAM_DEMO_MEMORY`, `OAM_DEMO_RECORD_CHUNKS`, etc.) will
all show 0 in the inspection report. A developer who runs `inspect-db` expecting
to see memory data will see only companion table counts.

Two options: add a note in the `inspect-db` output explaining that managed
table counts require running `verify-memory` or `run` first; or have `inspect-db`
also seed memory records (which requires an OpenAI key, removing the current
`require_openai_key=False` benefit).

### 2. Interactive Mode Scope Is Still In The User Message

`_scoped_interactive_message()` appends `user_id`, `agent_id`, `thread_id`, and
`case_id` to the user message before sending it to the agent. These belong in
the system instructions, not the user turn. Since the interactive mode uses a
fixed scope and fixed `DEMO_INSTRUCTIONS`, the scope could be injected into the
instructions string once per session start rather than appended to every user
message.

### 3. `gpt-5-mini` Model Name Needs Verification

The default model `gpt-5-mini` appears in `config.py`, `.env.example`, all test
fixtures, and the README. If this is not a real OpenAI model name, `uv run
agent-memory-demo run` will fail immediately with an API error for any developer
who follows the quickstart without reading the env var docs. Verify against the
OpenAI models API and pin to a known-good name.

### 4. `find_related_case` Is A Wrapper With A Misleading Name

`find_related_case` in `tools.py` delegates entirely to `search_memory` with
hardcoded `record_types`. It does not query the relational case table, use graph
traversal, or do anything case-specific. The name implies structural case
retrieval but the implementation is a semantic memory search with a filter.
This is not a bug, but a developer reading the tool name and then the code will
be confused. Either rename it (`search_similar_memories`) or add a comment
explaining the design.

---

## Summary

The demo now genuinely demonstrates the full `oracleagentmemory` library API
with explicit, labelled output at every step. The relational, JSON, vector, and
graph Oracle capabilities are all present and exercised by real code paths. The
`verify-memory` command provides a clean acceptance check for the two most
important capabilities. The three remaining issues are all minor: a zero-count
display in `inspect-db`, scope in the interactive user message, and an unverified
model name. The core demonstration is solid.
