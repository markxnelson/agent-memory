# Library Demo Quality Review

Date: 2026-05-05

## Summary

The honest answer is: not really, not yet. The structural work is solid but the
demo does not do a good job of demonstrating the key capabilities of the
`oracleagentmemory` library with clear examples.

---

## What The Library Offers vs. What The Demo Actually Calls

| Library API | Demo status |
|---|---|
| `OracleAgentMemory(...)` | Called once at startup — good |
| `memory.create_thread()` | Called — good |
| `thread.add_messages()` | Called, but extraction result is silent |
| `thread.add_memory()` | Called once with hardcoded content |
| `memory.add_memory()` | Called in the `save_memory` tool handler |
| `memory.add_agent()` | Called — good |
| `memory.add_user()` | **Never called** |
| `memory.search()` with `SearchScope` | Called, but inside a tool handler |
| `thread.search()` | **Never called** — only `memory.search()` is used |
| `thread.get_context_card()` | In a tool handler, **never triggered in scripted path** |
| `thread.get_summary()` | **Not used anywhere in the codebase** |
| `memory.get_thread()` | In a tool handler, **never triggered in scripted path** |
| `SchemaPolicy.RECREATE` | **Never used** — reset-db only resets the companion schema |

Roughly half the library's surface area is either absent or buried in tool
handlers that only run if the model decides to call them during a single
non-deterministic agent turn.

---

## The Fundamental Structural Problem

The interesting library calls are hidden inside OpenAI tool handlers. Whether a
user sees `get_context_card()`, `get_thread()`, or a cross-thread search
depends entirely on what the model decides to invoke for a given prompt on a
given run. That is fine for an *application* but it is a poor way to
*demonstrate a library*. Someone trying to learn how to use `oracleagentmemory`
cannot see the API being called with clear inputs and outputs.

At the scripted demo's most important moment:

```python
# demo.py — the agent turn is a black box
final_answer = agent_turn_runner(
    client=openai_client,
    ...
    user_message="Video calls are unstable again...",
    instructions=DEMO_INSTRUCTIONS,
)
lines.append("Final assistant answer:")
lines.append(final_answer)
```

A developer reading the output sees the answer but has no idea whether
`get_context_card()` was called, what `SearchScope` returned, or whether
anything from Oracle memory actually influenced the response.

---

## The Vector Capability Is Hollow

The `OAM_DEMO_RECORD_CHUNKS` table — the one that proves Oracle is doing vector
embedding and similarity search — contains zero rows after any command. Policy
content and case summaries are seeded into the companion schema but never passed
to the library. There is nothing to demonstrate that the vector side of the
library even works.

---

## What A Good Library Demo Looks Like

A convincing library demo should have explicit, labelled API calls with printed
inputs and outputs — not wrapped in tool dispatch. For example:

```
Step 3: Explicit durable memory
  Calling: thread.add_memory("Alex owns Model X router RX-1942, prefers morning updates")
  Result:  memory_id = mem_alex_router_preference
  DB:      OAM_DEMO_MEMORY now has 1 row

Step 4: Semantic search (no keyword match)
  Calling: memory.search("what device does this user have", scope=SearchScope(user_id="user_alex"))
  Result:  [memory] "Alex owns Model X router RX-1942..."   score=0.91
  DB:      OAM_DEMO_RECORD_CHUNKS has N rows (vector index active)

Step 5: Context card for Thread 1
  Calling: thread_1.get_context_card()
  Result:  Summary: "Alex reported Wi-Fi dropouts. Firmware check pending."
           Relevant memories: [router fact, preference fact]
           Recent messages: 2
```

The current demo does none of this. It runs an agent conversation and prints
the final answer. That demonstrates an *application pattern* but not the
*library*.

---

## Specific Missing Demonstrations

- `thread.search()` is never called. The distinction between `thread.search()`
  and `memory.search()` — and between `exact_thread_match=True` vs `False` —
  is one of the library's key scoping features and is completely absent.
- `thread.get_summary()` is not called anywhere in the codebase.
- `memory.get_thread()` is only in a tool handler that the model may never
  invoke.
- `memory.add_user()` is never called, so the user actor profile row is never
  created.
- `SchemaPolicy.RECREATE` is referenced in the plan but not used. The `reset-db`
  command only resets the companion schema, not the managed Agent Memory schema.
- Scope isolation (searching as a different user and confirming empty results)
  is never shown.

---

## Recommendation

The scripted demo in `demo.py` should be restructured so that the library API
calls are the story, not a side-effect of an LLM tool call. Each major API
should be called explicitly with labelled output showing the call, the result,
and the DB state after. The agent turn should be a capstone that shows
everything working together — not the only visible activity.

The tool handlers can remain as they are for the interactive mode and for the
agent turn capstone. But the scripted path needs a step-by-step walkthrough
where every key library call is visible.
