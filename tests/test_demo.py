from __future__ import annotations

import json
import unittest
from typing import Any

from agent_memory_demo.config import DemoConfig
from agent_memory_demo.demo import (
    INTERACTIVE_THREAD_ID,
    THREAD_1_ID,
    THREAD_2_ID,
    run_interactive_session,
    run_scripted_demo,
)
from tests.fakes import FakeConnection, FakeCursor
from tests.test_tools import FakeRecord, FakeSearchResult


class FakeThread:
    def __init__(self, thread_id: str) -> None:
        self.thread_id = thread_id
        self.messages: list[list[dict[str, str]]] = []
        self.memories: list[dict[str, str | None]] = []

    def add_messages(self, messages: list[dict[str, str]]) -> list[str]:
        self.messages.append(messages)
        return [f"{self.thread_id}_msg_{index}" for index, _ in enumerate(messages)]

    def add_memory(self, content: str, memory_id: str | None = None) -> str:
        self.memories.append({"content": content, "memory_id": memory_id})
        return memory_id or "generated-memory-id"

    def search(self, query: str, **kwargs: Any) -> list[FakeSearchResult]:
        exact_thread_match = kwargs.get("exact_thread_match", False)
        if exact_thread_match:
            return []
        return [
            FakeSearchResult(
                FakeRecord(
                    id="thread-search-1",
                    record_type="memory",
                    content="Thread search found Alex's router preference.",
                )
            )
        ]

    def get_context_card(self, **kwargs: Any):
        return type("ContextCard", (), {"content": "Context card with router history."})()

    def get_summary(self, **kwargs: Any):
        return type("Summary", (), {"content": "Thread summary about router dropouts."})()


class FakeMemory:
    def __init__(self) -> None:
        self.threads: dict[str, FakeThread] = {}
        self.agent_profiles: list[tuple[str, str]] = []
        self.user_profiles: list[tuple[str, str]] = []
        self.memories: list[dict[str, Any]] = []

    def create_thread(self, thread_id: str, **kwargs: Any) -> FakeThread:
        thread = FakeThread(thread_id)
        self.threads[thread_id] = thread
        return thread

    def search(self, **kwargs: Any) -> list[FakeSearchResult]:
        scope = kwargs.get("scope")
        user_id = scope["user_id"] if isinstance(scope, dict) else getattr(scope, "user_id", None)
        if user_id == "user_blair":
            return []
        return [
            FakeSearchResult(
                FakeRecord(
                    id="mem-1",
                    record_type="memory",
                    content="Alex owns router RX-1942 and prefers concise morning updates.",
                )
            )
        ]

    def add_agent(self, agent_id: str, information: str) -> str:
        self.agent_profiles.append((agent_id, information))
        return agent_id

    def add_user(self, user_id: str, information: str) -> str:
        self.user_profiles.append((user_id, information))
        return user_id

    def add_memory(self, content: str, **kwargs: Any) -> str:
        self.memories.append({"content": content, **kwargs})
        return kwargs.get("memory_id") or "generated-memory-id"

    def get_thread(self, thread_id: str) -> FakeThread:
        return self.threads[thread_id]


class ScriptedDemoTest(unittest.TestCase):
    def test_run_scripted_demo_creates_threads_memories_and_transcript(self) -> None:
        memory = FakeMemory()
        connection = FakeConnection(
            cursor_obj=FakeCursor(
                errors_by_keyword={"DROP": RuntimeError("ORA-00942 missing")},
                results_by_keyword={
                    "COUNT(*)": [(1,)],
                    "GRAPH_TABLE": [
                        (
                            "user_alex",
                            "acct_river_house",
                            "router_rx_1942",
                            "case_wifi_dropout_001",
                            "policy_router_firmware_before_escalation",
                        )
                    ],
                    "FROM OAM_DEMO_APP_CASE": [
                        ("case_wifi_dropout_001", "Wi-Fi dropouts", json.dumps({"status": "open"}))
                    ],
                },
            )
        )

        transcript = run_scripted_demo(
            config=_config(),
            connection=connection,
            memory=memory,
            openai_client=object(),
            agent_turn_runner=lambda **kwargs: "Ask for firmware before escalation.",
        )

        self.assertIn(THREAD_1_ID, memory.threads)
        self.assertIn(THREAD_2_ID, memory.threads)
        self.assertEqual(
            memory.threads[THREAD_1_ID].memories[0]["memory_id"],
            "mem_alex_router_preference",
        )
        self.assertEqual(memory.agent_profiles[0][0], "support_agent")
        self.assertEqual(memory.user_profiles[0][0], "user_alex")
        self.assertTrue(
            any(
                call["memory_id"] == "mem_case_wifi_dropout_001_summary"
                for call in memory.memories
            )
        )
        self.assertIn("Checking for auto-extracted memories", transcript.render())
        self.assertIn("Similarity search results for the follow-up case", transcript.render())
        self.assertIn("Graph relationship paths for user_alex", transcript.render())
        self.assertIn("Calling: memory.get_thread('thread_initial_support')", transcript.render())
        self.assertIn("Thread 2 broad thread.search", transcript.render())
        self.assertIn("Scope isolation search for user_blair", transcript.render())
        self.assertIn("Thread 1 context card", transcript.render())
        self.assertIn("Thread 1 summary", transcript.render())
        self.assertEqual(transcript.final_answer, "Ask for firmware before escalation.")


class InteractiveSessionTest(unittest.TestCase):
    def test_run_interactive_session_exits_on_quit(self) -> None:
        outputs: list[str] = []
        prompts = iter(["quit"])

        run_interactive_session(
            config=_config(),
            connection=FakeConnection(),
            memory=FakeMemory(),
            openai_client=object(),
            prompt_reader=lambda prompt: next(prompts),
            output_writer=outputs.append,
            agent_turn_runner=lambda **kwargs: "unused",
        )

        self.assertIn("Interactive Oracle AI Agent Memory demo. Type 'quit' to exit.", outputs)
        self.assertIn("Goodbye.", outputs)

    def test_run_interactive_session_runs_agent_for_message(self) -> None:
        outputs: list[str] = []
        prompts = iter(["help with router", "quit"])
        seen_messages: list[str] = []
        seen_instructions: list[str] = []
        memory = FakeMemory()

        def runner(**kwargs):
            seen_messages.append(kwargs["user_message"])
            seen_instructions.append(kwargs["instructions"])
            return "Ask for firmware."

        run_interactive_session(
            config=_config(),
            connection=FakeConnection(),
            memory=memory,
            openai_client=object(),
            prompt_reader=lambda prompt: next(prompts),
            output_writer=outputs.append,
            agent_turn_runner=runner,
        )

        self.assertEqual(seen_messages, ["help with router"])
        self.assertIn("current thread_id=thread_interactive_support", seen_instructions[0])
        self.assertIn(INTERACTIVE_THREAD_ID, memory.threads)
        self.assertEqual(memory.threads[INTERACTIVE_THREAD_ID].messages[0][0]["role"], "user")
        self.assertEqual(memory.threads[INTERACTIVE_THREAD_ID].messages[1][0]["role"], "assistant")
        self.assertIn("assistant> Ask for firmware.", outputs)


def _config() -> DemoConfig:
    return DemoConfig(
        openai_api_key="sk-test",
        openai_model="gpt-5-mini",
        openai_embedding_model="text-embedding-3-small",
        openai_memory_llm_model="gpt-5-mini",
        oracle_free_image="oracle:test",
        oracle_memory_table_prefix="OAM_DEMO_",
        oracle_app_table_prefix="OAM_DEMO_APP_",
        log_level="INFO",
    )


if __name__ == "__main__":
    unittest.main()
