# Memory Types, Oracle Storage, And OpenAI SDK Review

Date: 2026-05-06

Focused on two questions:
1. Does the demo clearly highlight the different kinds of memory and how they
   are stored in Oracle with different data types?
2. Does it clearly show how the different kinds of memory are used in the
   OpenAI agent SDK?

---

## Short Answer

On both questions: partially, but with a significant gap. The code exercises
all the right APIs and Oracle capabilities, but neither the demo output nor the
README ever frames what the user is watching in terms of memory types. A
developer reading the output sees a series of API calls and SQL results without
a mental model to hang them on. The Oracle data type layer — which is the core
value proposition of the product — is almost completely invisible at runtime.

---

## Question 1: Memory Types And Oracle Storage

### What is exercised (good)

The code does touch all the meaningful storage tiers:

| Library operation | Oracle backing |
|---|---|
| `memory.add_user()` / `memory.add_agent()` | `OAM_DEMO_ACTOR_PROFILE` — relational row |
| `thread.add_messages()` | `OAM_DEMO_MESSAGE` — relational rows |
| `thread.add_memory()` / `memory.add_memory()` | `OAM_DEMO_MEMORY` — row + vector chunks in `OAM_DEMO_RECORD_CHUNKS` |
| `memory.search()` / `thread.search()` | Oracle vector similarity search against `OAM_DEMO_RECORD_CHUNKS` |
| `thread.get_context_card()` / `thread.get_summary()` | Derived from `OAM_DEMO_MESSAGE` + `OAM_DEMO_MEMORY` |
| Companion `state_json` CLOB | `OAM_DEMO_APP_CASE.state_json` — CLOB IS JSON |
| `CREATE PROPERTY GRAPH` / `GRAPH_TABLE` | Vertex/edge relational tables + SQL Property Graph |

### What the demo output and README do not tell the reader

**The memory taxonomy is never named.** The library has distinct memory
categories — episodic/working (thread messages), semantic/durable (explicit
and extracted memories), procedural (actor profiles), and
retrieval/vector (record chunks for similarity search). The demo calls the
right APIs for each but never labels what kind of memory is being demonstrated.
A developer reading the runtime output sees `"Saved explicit durable memory"`
and `"Added Thread 1 messages..."` but has no framing connecting those to a
memory taxonomy.

**The Oracle data type for each tier is never shown.** This is the biggest gap.
The product's value proposition is that different kinds of memory are backed by
different Oracle data types in the same database. That mapping is:

| Memory kind | Oracle data type / feature |
|---|---|
| Thread messages and actor profiles | Relational columns (`VARCHAR2`, `CLOB`, `NUMBER`) |
| Durable memory metadata | `CLOB` with JSON metadata |
| Vector embeddings for similarity | `VECTOR` type in `OAM_DEMO_RECORD_CHUNKS` |
| JSON workflow state | `CLOB` with `IS JSON` constraint, queried with `JSON_VALUE` |
| Relationship graph | SQL Property Graph / `GRAPH_TABLE` over relational vertex/edge rows |

None of this mapping appears in the scripted demo output. The inspection report
shows row counts for the managed tables and graph paths, but never explains what
data types store what. The README's SQL inspection queries include
`user_tab_columns` (which would show column types) but that query is buried in
the hands-on SQL section, not surfaced in any automated output.

**The auto-extraction flow is invisible.** `thread.add_messages()` with an LLM
configured may automatically extract durable facts into `OAM_DEMO_MEMORY`.
The demo prints `"Checking for auto-extracted memories..."` but the user cannot
tell from the output whether the entries returned came from auto-extraction or
from the explicit `thread.add_memory()` call that immediately follows. The
distinction between explicit and auto-extracted durable memory — a meaningful
capability — is blurred.

**RECORD_CHUNKS is never described.** The demo populates `OAM_DEMO_RECORD_CHUNKS`
via `seed_memory_records()` and the inspection report shows its row count, but
neither the demo output nor the README explains that this table holds vector
embeddings, that it uses Oracle's `VECTOR` data type, or that similarity search
queries against it. A developer who does not already know what
`OAM_DEMO_RECORD_CHUNKS` is will not understand what they are looking at in the
inspection report.

### What would fix this

**Option A — Add a memory-type map section to the README.** A single table
mapping memory concept → library API → Oracle table → Oracle data type would
make the product's value immediately legible. Something like:

```
| Memory kind       | Library API                     | Oracle table             | Oracle data type         |
|-------------------|---------------------------------|--------------------------|--------------------------|
| Working / thread  | thread.add_messages()           | OAM_DEMO_MESSAGE         | VARCHAR2 / CLOB          |
| Durable / fact    | add_memory() / thread.search()  | OAM_DEMO_MEMORY          | CLOB + JSON metadata     |
| Vector / RAG      | memory.search() (similarity)    | OAM_DEMO_RECORD_CHUNKS   | VECTOR (embeddings)      |
| Procedural        | add_agent() / add_user()        | OAM_DEMO_ACTOR_PROFILE   | VARCHAR2 / CLOB          |
| JSON workflow     | update_case_state tool          | OAM_DEMO_APP_CASE        | CLOB IS JSON             |
| Graph / relation  | explain_relationships tool      | vertex + edge tables     | SQL Property Graph       |
```

**Option B — Add section banners in the scripted demo output.** Before each
cluster of API calls, print a labelled header:

```
[WORKING MEMORY] thread.add_messages — stored as relational rows in OAM_DEMO_MESSAGE
[DURABLE MEMORY] thread.add_memory — stored as CLOB + vector chunk in OAM_DEMO_MEMORY / OAM_DEMO_RECORD_CHUNKS
[VECTOR SEARCH] memory.search — Oracle vector similarity against OAM_DEMO_RECORD_CHUNKS (VECTOR type)
```

This costs very few lines and gives the reader a frame of reference without
requiring them to cross-reference the README.

**Option C — Add a data-type evidence section to the inspection report.**
The `InspectionReport.render()` method in `inspect.py` currently shows row
counts and graph paths. Adding even one row that shows column names and data
types for the key managed tables (or surfacing the `user_tab_columns` result
as an automated step) would make Oracle's role concrete.

---

## Question 2: Memory Types In The OpenAI Agent SDK

### What is visible (good)

The agent turn in `demo.py` now uses a realistic user message with scope in
the instructions. The `tool_call_observer` callback prints each tool call with
its JSON arguments and a compact result summary. The tool schemas registered
with the Responses API are clearly written.

### What is not explained

**The tool schemas do not say which memory type they target.** The `description`
field for each tool is functional ("Search scoped Oracle AI Agent Memory
records", "Save an explicit durable memory") but does not tell the model — or
a developer reading the schemas — which kind of memory each tool operates on
or what Oracle storage is involved. Compare:

Current:
```python
"description": "Search scoped Oracle AI Agent Memory records."
```

Improved:
```python
"description": (
    "Semantic / vector similarity search over Oracle AI Agent Memory. "
    "Queries durable memories and message history using Oracle vector search "
    "(RECORD_CHUNKS table). Use for finding prior cases, preferences, or facts."
)
```

This matters because the model uses these descriptions to decide which tool to
call. A richer description makes the model's tool selection more reliable and
teaches the reader why each tool exists.

**There is no demonstration of the model choosing different memory tools for
different needs.** The scripted demo pre-seeds data and then runs a single
agent turn. The model may call `search_memory`, `find_related_case`,
`explain_relationships`, `update_case_state`, and `inspect_memory_tables` —
but only if the model decides to. There is no part of the demo that deliberately
shows:

- "For working memory / thread context, the model calls `get_context`."
- "For durable fact lookup, the model calls `search_memory`."
- "For relationship traversal, the model calls `explain_relationships`."

The connection between tool choice and memory type is implicit and
non-deterministic. A developer learning how to integrate Oracle Agent Memory
with an OpenAI agent cannot tell from the demo when to use which tool or why.

**The `save_memory` tool is not reliably exercised.** The model is instructed
to use memory tools but is not explicitly prompted to save a new memory during
the agent turn. Whether `save_memory` gets called depends on the model's
judgment. A demo meant to show how different memory types are written should
include at least one turn where the model is prompted to save a new fact, so
the write path for durable memory through the Responses API tool loop is visible.

**The interactive mode still injects scope in the user message.** Each
interactive turn appends `user_id`, `agent_id`, `thread_id`, and `case_id` to
the user message. For a demo of how memory-aware agents work with OpenAI, the
pattern shown should be the production-appropriate one: scope context belongs
in the system `instructions`, not in the user turn.

### What would fix this

1. **Enrich the tool descriptions** with one sentence each explaining which
   memory type the tool targets and what Oracle storage backs it.

2. **Add a fixed demonstration of each tool type in the scripted turn.** Rather
   than relying on the model to call every tool opportunistically, include at
   least one scripted observation per tool category. For example, the scripted
   path already calls `thread.search()` and `get_context_card()` directly —
   the same approach could be applied for the `save_memory` tool path by
   explicitly inserting a model turn where the prompt strongly guides a
   `save_memory` call.

3. **Move scope injection to `instructions` in interactive mode.** The
   `_scoped_interactive_message()` function should be removed and its content
   prepended to `DEMO_INSTRUCTIONS` once at session start. This makes the
   interactive mode a correct exemplar of how to build a memory-scoped assistant.

---

## Summary

The code is complete and correct at the API level. All memory types are
exercised, all Oracle storage tiers are used, and tool call visibility is good.
The remaining gap is entirely in how the demo *explains itself to the reader*.

The three highest-value additions are:
1. A memory-type → Oracle data type mapping table in the README.
2. Section banners in the scripted demo output labelling each memory category.
3. Richer tool schema descriptions connecting each tool to a memory type and
   Oracle storage backing.

These are documentation and framing changes, not code changes. The underlying
implementation is ready; what it needs is narration.
