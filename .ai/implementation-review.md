# Implementation Review

Date: 2026-05-05

## Overall Assessment

The implementation is structurally solid and meets the majority of the README
requirements. The project layout, dependency management, CLI commands, module
decomposition, error handling, test coverage, README, and `.env.example` are
all done well. The code is clean Python that follows PEP 8 and the plan
architecture.

However, there are meaningful gaps in what the running demo actually
*demonstrates*. Several Oracle capabilities that are meant to be the point of
the example are either absent, hollow, or invisible at runtime. These gaps are
fixable without restructuring the project.

---

## Strengths

- **Standalone out of the box.** `testcontainers`, faststart image default, and
  `.env.example` are all correctly configured. A developer can clone and run.
- **Module separation is correct.** `config`, `container`, `memory`, `schema`,
  `seed`, `tools`, `agent`, `demo`, `inspect`, `cli` each have a single clear
  responsibility.
- **All four CLI commands are implemented.** `run`, `interactive`, `inspect-db`,
  and `reset-db` all exist and are wired correctly.
- **Relational + JSON + Graph are genuinely in the schema.** The companion
  schema has FK-constrained relational tables, `IS JSON`-constrained CLOB
  columns, and a real `CREATE PROPERTY GRAPH` with `GRAPH_TABLE` traversal.
  This is the right approach.
- **Test suite uses fakes and runs without Docker or OpenAI keys.** Good
  discipline. Coverage spans config, schema, seed, tools, agent loop, demo
  orchestration, and CLI smoke tests.
- **Error handling is user-friendly.** Distinct exception types with helpful
  messages for missing key, Docker unavailable, and schema errors.
- **README is excellent.** Prerequisites, quickstart, command descriptions, SQL
  inspection queries, troubleshooting, and a second-terminal hands-on inspection
  path are all present.

---

## High-Priority Issues

These are meaningful gaps that leave the demo hollow in specific areas.

### 1. Vector / RAG Capability Is Not Demonstrated

This is the most significant gap. The policy content (`PolicySeed.content`) is
seeded only into the app-owned `OAM_DEMO_APP_POLICY` table. It is never passed
to `memory.add_memory()` or `thread.add_messages()`, so Oracle Agent Memory
never embeds it. The `OAM_DEMO_RECORD_CHUNKS` table will always be empty when
`inspect-db` or `run` is executed.

The README says "Oracle vector search through Agent Memory record chunks" and
the plan capability matrix lists this as a required demo step. As implemented,
there is nothing to demonstrate it.

**Recommendation:** After seeding, pass policy content and prior-case summaries
into `memory.add_memory()` with the appropriate `user_id`/`agent_id` scope.
This will populate `RECORD_CHUNKS` and allow `search_memory` to return results
via vector similarity. Add a demo beat that searches for a semantically related
query (e.g., "what should I check before escalating") and shows the returned
policy snippet.

### 2. Scope Isolation Is Not Demonstrated Or Tested

The plan and capability matrix both require showing that a search scoped to
`user_blair` does not return `user_alex`'s memories. This is the key governance
capability of the product. Neither the scripted demo nor the test suite includes
this comparison. A developer reading the output would have no evidence that
scoped access works.

**Recommendation:** In the scripted demo, after saving Alex's explicit memory,
run a second `search_memory` call scoped to `user_id="user_blair"` and print
the result (expected: empty). Add a unit test in `test_tools.py` that uses a
fake memory returning results only for `user_alex`.

### 3. Thread Continuity / Reopening Is Not Demonstrated

The plan requires showing `memory.get_thread()` to reopen Thread 1 from a
new client or after Thread 2 is created. The scripted demo creates Thread 2
as a new thread but never reopens Thread 1 by ID to show that prior messages
and memories persist. `get_thread()` is only called in `tools.py` (for the
`get_context` tool), and even there it is not triggered in the scripted path.

**Recommendation:** Add a demo beat after Thread 2 is created that calls
`memory.get_thread(THREAD_1_ID)` and calls `get_context_card()` on it,
printing the result. This proves thread continuity and shows the context card
capability in the scripted output.

### 4. `add_user()` Is Never Called

The capability matrix requires creating a `user_alex` actor profile row in
`OAM_DEMO_ACTOR_PROFILE`. `memory.add_agent()` is called in `demo.py` to
create the support agent profile, but `memory.add_user()` is never called.
The actor profile table will only have one row (the agent), never the user.

**Recommendation:** Call `memory.add_user(USER_ID, "Alex - River House account, prefers concise morning updates.")` in the scripted demo before Thread 1 is created, and add a line to the transcript confirming it.

### 5. Tool Call Arguments Are Not Printed

The README says the `run` command "prints each conversation turn, tool call,
memory result, and final answer." The scripted demo prints the final answer but
the tool-calling loop in `agent.py` is entirely silent. A user running the demo
cannot see which tools were invoked, what arguments were passed, or what Oracle
returned. This is the core behavior the demo is meant to illustrate.

**Recommendation:** Add a `tool_call_observer` callback parameter to
`run_agent_turn`. In the scripted demo, pass a callback that appends formatted
tool call lines to the transcript. At minimum, print the tool name and a
one-line summary of the result for each call. This is the most important
visibility improvement for the demo experience.

---

## Medium-Priority Issues

### 6. Exact vs. Broad Thread Matching Is Not Compared

The plan requires demonstrating `exact_thread_match=False` vs `True` as a
contrast case showing that Thread 2 can retrieve Thread 1 memories (broad) or
cannot (exact). The scripted demo calls `search_memory` but does not repeat the
call with `exact_thread_match=True` to show the difference.

**Recommendation:** Add two consecutive `search_memory` calls in the demo —
one with `exact_thread_match=False` (showing cross-thread retrieval) and one
with `exact_thread_match=True` (showing isolation) — and print both results
side by side.

### 7. `get_context_card()` Output Is Not Shown

`thread.get_context_card()` is implemented in `tools.py` and registered as a
tool, but the scripted demo transcript never shows its output. The context card
is one of the most compelling features of the library (compressed summary +
relevant records + recent messages in one prompt-ready payload) and it deserves
explicit visibility.

**Recommendation:** After Thread 2 is created, explicitly call
`thread_2.get_context_card()` or invoke the `get_context` tool and print the
result as a labelled section in the transcript.

### 8. The Scripted Demo Prompt Embeds Scope In The User Message

In `demo.py`, the `user_message` passed to `run_agent_turn` is:

```
Video calls are unstable again. Known scope: user_id=user_alex,
agent_id=support_agent, current thread_id=thread_followup_support...
```

Embedding scope identifiers in a user-facing message is unrealistic and
confusing to a developer reading the output. In production, the agent
infrastructure injects scope — the user never types it. This undermines the
demonstration of how Oracle memory naturally resolves context.

**Recommendation:** Move scope context into the `instructions` field (system
prompt) rather than the user message. The user message should be what a real
user would type. Something like:

```python
instructions = (
    f"{DEMO_INSTRUCTIONS}\n\n"
    f"Active scope: user_id={USER_ID}, agent_id={AGENT_ID}, "
    f"thread_id={THREAD_2_ID}, case_id=case_connectivity_followup_002."
)
```

### 9. OpenAI Model Name Needs Verification

The default model is `gpt-5-mini` in `config.py` and `.env.example`. This
needs to be a verified, currently available OpenAI model name. If this was
inferred rather than confirmed against the OpenAI models API, it should be
replaced with a known-good name. A wrong default here will cause an immediate
API error on first `run`.

---

## Low-Priority Issues

### 10. `find_related_case` Is Not A Vector Demo — It Is Just `search_memory`

The `find_related_case` tool handler in `tools.py` is a thin wrapper around
`search_memory` with hardcoded `record_types`. It does not use any
case-specific logic, graph traversal, or distinct retrieval approach. The name
implies semantic case similarity but the implementation does not add anything
over `search_memory` directly.

Either rename it to avoid misleading the reader, or implement it distinctly
(e.g., fetch the case title/symptoms from the relational table and use those as
the search query, making the Oracle memory retrieval more concrete).

### 11. `inspect-db` Managed Table Counts Are Always Zero

The `inspect-db` command resets and seeds companion data but does not
initialize the Oracle Agent Memory schema or add any agent memory rows. The
managed table counts (`OAM_DEMO_THREAD`, `OAM_DEMO_MEMORY`, etc.) will always
be 0. The command is useful for companion schema inspection but misleading for
the managed schema side.

Either add a note in the output explaining this, or have `inspect-db`
optionally run a lightweight memory initialization so the managed tables are
populated.

### 12. Connection Pool Is Used In Single-Connection Mode

`create_connection_pool` creates an `oracledb` pool (min=1, max=4) but the CLI
immediately acquires one connection and holds it for the entire command
lifetime. The pool is not used to parallelize or multiplex access, so it adds
complexity without benefit in the current single-threaded demo.

This is not a functional issue, but it could confuse readers who expect to see
pool-level concurrency. A single `oracledb.connect()` would be simpler and
equally correct for the demo.

### 13. `testcontainers[oracle]` vs `testcontainers[oracle-free]`

`pyproject.toml` depends on `testcontainers[oracle]`. The plan specified
`testcontainers[oracle-free]`. Verify that `testcontainers[oracle]` is the
correct extra name that pulls in `OracleDbContainer`. If it is not, `uv sync`
will succeed but the import will fail at runtime.

---

## Capability Coverage Matrix

| Capability | Status | Notes |
| --- | --- | --- |
| Relational schema (FK constraints) | Done | Customer, device, case, policy tables with FK |
| JSON state (`IS JSON`, `JSON_VALUE`) | Done | `state_json` column and inspection queries |
| Oracle SQL Property Graph (`GRAPH_TABLE`) | Done | `CREATE PROPERTY GRAPH` + traversal SQL |
| Vector/RAG (RECORD_CHUNKS) | **Missing** | Policy content never embedded; table always empty |
| Thread messages / auto-extraction | Partial | Messages added, extraction checked but silent |
| Explicit durable memory | Done | `add_memory` called with stable ID |
| User profile (`add_user`) | **Missing** | Never called; actor profile table incomplete |
| Agent profile (`add_agent`) | Done | Called in both scripted and interactive |
| Context card (`get_context_card`) | Partial | Implemented in tools but not shown in output |
| Thread continuity (`get_thread`) | **Missing** | Thread never reopened by ID in demo |
| Scoped retrieval | Done (partial) | search_memory uses SearchScope; cross-user not compared |
| Scope isolation (cross-user) | **Missing** | user_blair comparison absent |
| Exact vs. broad thread match | **Missing** | Only one mode demonstrated |
| Tool call visibility | **Missing** | Agent loop is silent; calls not logged |
| Context compression (`get_summary`) | Not present | Not implemented or demonstrated |

---

## Summary

The foundation is right. The project structure, module design, schema
architecture, test approach, and README are all good. The four critical
improvements before the demo is meaningful are:

1. **Embed policy/case content into Oracle Agent Memory** so the RECORD_CHUNKS
   table is populated and vector similarity search is real.
2. **Add `add_user()` call** to create the user actor profile.
3. **Add scope isolation comparison** (user_alex vs. user_blair search).
4. **Log tool calls** during the agent turn so the core capability is visible.

The remaining items (thread continuity, context card output, exact/broad thread
match comparison, prompt realism) are high-value polish that would make the
demo substantially more instructive.
