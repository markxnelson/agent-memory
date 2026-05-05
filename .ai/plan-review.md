# Research Requirements Plan: Review And Feedback

Date: 2026-05-04

## Strengths

The plan is genuinely strong in several areas:

- **Scope and structure** are appropriate — research-first, no premature implementation, well-organized sections.
- **Capability matrix** (Section 5) is excellent and directly traceable to library APIs. This will be very useful during implementation.
- **Scenario choice** (customer support) is good — it naturally exercises facts, relationships, context, state, and similarity without needing external systems.
- **Test and acceptance plan** (Section 6) covers the key paths (fresh clone, persistence, scope isolation, DB visibility) clearly.
- **Security/scoping** is called out explicitly, including the cross-user leakage prevention test.

---

## Issues And Recommendations

### 1. The "26ai" Image Question Is Left Unresolved — This Is a Blocker

The plan lists this as an open review item but it should be answerable now. The "26ai" in the README almost certainly refers to the Oracle AI Agent Memory product line (versioned 26.x), not a special Docker tag. The gvenzl image `23.26.1` is Oracle Database Free 23c (also branded "Oracle 23ai"), and the Agent Memory product `26.4.0` runs on top of it. These are two different version numbers for two different things.

**Recommendation:** Resolve this in the plan definitively: state that `gvenzl/oracle-free:23.26.1-slim` is Oracle 23ai (23c Free), which is the correct substrate for Oracle AI Agent Memory 26.4.x, and that "26ai" in the README refers to the Agent Memory product version, not the database image tag. Remove it from open items.

Also consider defaulting to `23.26.1-slim-faststart` rather than `23.26.1-slim`. Oracle Free containers are notoriously slow to start (3–5 minutes). The `faststart` variant ships with a pre-expanded datafile and starts significantly faster. For a demo meant to be cloned and run, this matters for first impressions.

---

### 2. OpenAI Model Name Looks Wrong

The plan uses `gpt-5.4-mini` as the default model. Verify this model ID exists and is correct. If this was inferred rather than confirmed from the OpenAI models page, it should be replaced with a verified model name (e.g., `gpt-4.1-mini` or `gpt-4o-mini`). A bad default here will break the demo for anyone who clones it without reading the env var table.

**Recommendation:** Pin to a verified, currently-available OpenAI model name. Put the verified model name in the plan and cite the source.

---

### 3. LiteLLM/Embedder Configuration Detail Is Missing

`oracleagentmemory` uses LiteLLM internally for its `Embedder` and `Llm` adapters. The plan acknowledges this but doesn't say how the demo will configure them. For example, does the user pass `openai/text-embedding-3-small` as a LiteLLM model string? Does the `OPENAI_API_KEY` environment variable flow through automatically via LiteLLM's standard env lookup, or does it need to be explicitly passed?

**Recommendation:** Add a concrete configuration sketch showing how `OracleAgentMemory` is instantiated with an embedder and LLM adapter wired to OpenAI. Even pseudocode is enough. This will surface any credential-passing complexity before implementation.

---

### 4. Missing: Container Lifecycle After Demo

The plan doesn't say what happens to the Oracle container after each command completes. Testcontainers by default destroys the container when the Python process exits. This means `inspect-db` can't be run after `run` unless both share the same process or the container is kept alive.

**Recommendation:** Decide explicitly: either (a) the `run` command keeps the container alive and prints "container still running, inspect with inspect-db" instructions, (b) all commands start their own container fresh (simpler but slower), or (c) there is a `start` / `stop` lifecycle pair. The plan should specify which model to implement.

---

### 5. `.env.example` File Not Mentioned

The plan lists required env vars but doesn't call for a `.env.example` file. For a "clone and run" repo, this is a significant UX gap — users need to know what to put in a `.env` file without reading a table buried in a plan document.

**Recommendation:** Add a requirement to include a `.env.example` with all variables, sensible defaults pre-filled, and a comment on each line explaining where to get the value (e.g., `OPENAI_API_KEY=sk-...  # get from platform.openai.com/api-keys`).

---

### 6. Entry Point / Package Structure Not Specified

The plan says `uv run agent-memory-demo run` but doesn't specify the Python package name, the module structure, or how the CLI entry point is declared in `pyproject.toml`. This ambiguity will slow down the start of implementation.

**Recommendation:** Add a minimal project layout to Section 7, e.g.:

```
pyproject.toml
.env.example
src/
  agent_memory_demo/
    __init__.py
    cli.py          # typer app with run/interactive/inspect-db/reset-db commands
    container.py    # testcontainers lifecycle
    memory.py       # OracleAgentMemory setup
    agent.py        # OpenAI tool-calling loop
    seed.py         # companion schema seed data
    inspect.py      # DB inspection queries
```

And specify the `pyproject.toml` entry point:

```toml
[project.scripts]
agent-memory-demo = "agent_memory_demo.cli:app"
```

---

### 7. Automatic Memory Extraction Step Needs More Precision

Section 4 says "Add a conversation containing durable facts" to trigger automatic extraction, but it doesn't specify what the scripted demo conversation will contain or how the demo will make extraction visible to the user. Extraction happens asynchronously (or on `add_messages`) — the demo needs to show the extracted rows appearing, not just assume they exist.

**Recommendation:** Add a scripted demo beat that explicitly pauses after `add_messages` and prints "Checking for auto-extracted memories..." before querying the memory table. This makes the extraction behavior observable rather than invisible.

---

### 8. README Contents Not Specified

The requirements say the repo should be standalone and runnable after clone. The plan covers what the code does but doesn't specify what the project `README.md` should contain — prerequisites (Docker, Python version, OpenAI key), setup steps, what the user will see when they run it, etc.

**Recommendation:** Add a brief section describing the expected README structure. At minimum: prerequisites, 3-step quickstart, what each command does, and a short description of the Oracle memory types demonstrated.

---

## Minor Observations

- **Section 3** refers to "OpenAI Responses API" — confirm whether `oracleagentmemory` is compatible with the newer Responses API endpoint vs. Chat Completions. If there's any ambiguity, default to Chat Completions which has broader ecosystem compatibility.
- **Section 4's companion schema prefix** (`OAM_DEMO_APP_`) is good but should also appear in the capability matrix so it's clear which tables are managed vs. app-owned.
- **Open Review Item 3** (scripted vs. interactive in phase 2) — given the README explicitly asks for both, this shouldn't be an open item. Both should be in scope unless there's a reason to defer interactive mode.

---

## Summary

The plan is a solid foundation. The most important gaps to resolve before implementation are:

1. Definitively close the container image / "26ai" question.
2. Verify the OpenAI model name.
3. Specify the LiteLLM/embedder wiring with a concrete configuration sketch.
4. Decide on container lifecycle between commands.
5. Add a `.env.example` requirement and a minimal project layout.

Fix those and the plan is ready to hand off for implementation.
