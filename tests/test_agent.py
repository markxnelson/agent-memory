from __future__ import annotations

import json
import unittest
from dataclasses import dataclass
from typing import Any

from agent_memory_demo.agent import (
    OPENAI_TOOL_SCHEMAS,
    AgentLoopError,
    ToolCall,
    dispatch_tool_call,
    extract_response_text,
    extract_tool_calls,
    run_agent_turn,
)
from agent_memory_demo.config import DemoConfig
from agent_memory_demo.tools import ToolContext
from tests.fakes import FakeConnection
from tests.test_tools import FakeMemory


@dataclass
class FakeResponse:
    id: str
    output: list[dict[str, Any]]
    output_text: str | None = None


class FakeResponses:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = responses
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> FakeResponse:
        self.calls.append(kwargs)
        return self.responses.pop(0)


class FakeClient:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = FakeResponses(responses)


class AgentLoopTest(unittest.TestCase):
    def test_openai_tool_schemas_use_strict_function_calling(self) -> None:
        for tool_schema in OPENAI_TOOL_SCHEMAS:
            self.assertTrue(tool_schema["strict"], tool_schema["name"])
            self.assertFalse(tool_schema["parameters"]["additionalProperties"])
            required = set(tool_schema["parameters"]["required"])
            properties = set(tool_schema["parameters"]["properties"])
            self.assertEqual(required, properties, tool_schema["name"])

    def test_extract_tool_calls_supports_response_output_items(self) -> None:
        calls = extract_tool_calls(
            FakeResponse(
                id="resp-1",
                output=[
                    {
                        "type": "function_call",
                        "call_id": "call-1",
                        "name": "search_memory",
                        "arguments": json.dumps({"query": "router", "user_id": "user_alex"}),
                    }
                ],
            )
        )

        self.assertEqual(calls[0].name, "search_memory")
        self.assertEqual(calls[0].arguments["query"], "router")

    def test_extract_response_text_prefers_output_text(self) -> None:
        text = extract_response_text(FakeResponse(id="resp-1", output=[], output_text="Done"))

        self.assertEqual(text, "Done")

    def test_dispatch_unknown_tool_raises(self) -> None:
        with self.assertRaises(AgentLoopError):
            dispatch_tool_call(_context(), ToolCall("call-1", "missing_tool", {}))

    def test_dispatch_invalid_tool_arguments_returns_model_visible_error(self) -> None:
        response = dispatch_tool_call(
            _context(),
            ToolCall("call-1", "update_case_state", {"case_id": "case-1"}),
        )

        self.assertEqual(response["error"], "invalid_tool_arguments")
        self.assertEqual(response["tool_name"], "update_case_state")

    def test_run_agent_turn_executes_tool_call_and_returns_final_text(self) -> None:
        client = FakeClient(
            [
                FakeResponse(
                    id="resp-1",
                    output=[
                        {
                            "type": "function_call",
                            "call_id": "call-1",
                            "name": "search_memory",
                            "arguments": json.dumps({"query": "router", "user_id": "user_alex"}),
                        }
                    ],
                ),
                FakeResponse(
                    id="resp-2",
                    output=[],
                    output_text="Use the remembered router details.",
                ),
            ]
        )

        text = run_agent_turn(
            client=client,
            config=_config(),
            tool_context=_context(),
            user_message="What should we do next?",
            instructions="Help with support.",
        )

        self.assertEqual(text, "Use the remembered router details.")
        self.assertEqual(client.responses.calls[0]["model"], "gpt-5-mini")
        self.assertEqual(client.responses.calls[1]["previous_response_id"], "resp-1")
        self.assertEqual(client.responses.calls[1]["input"][0]["call_id"], "call-1")

    def test_run_agent_turn_observes_tool_calls_and_results(self) -> None:
        client = FakeClient(
            [
                FakeResponse(
                    id="resp-1",
                    output=[
                        {
                            "type": "function_call",
                            "call_id": "call-1",
                            "name": "search_memory",
                            "arguments": json.dumps({"query": "router", "user_id": "user_alex"}),
                        }
                    ],
                ),
                FakeResponse(id="resp-2", output=[], output_text="Done."),
            ]
        )
        observed = []

        run_agent_turn(
            client=client,
            config=_config(),
            tool_context=_context(),
            user_message="What should we do next?",
            instructions="Help with support.",
            tool_call_observer=lambda tool_call, result: observed.append((tool_call, result)),
        )

        self.assertEqual(observed[0][0].name, "search_memory")
        self.assertEqual(observed[0][1]["results"][0]["id"], "mem-1")


def _context() -> ToolContext:
    return ToolContext(
        memory=FakeMemory(),
        connection=FakeConnection(),
        memory_prefix="OAM_DEMO_",
        app_prefix="OAM_DEMO_APP_",
    )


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
