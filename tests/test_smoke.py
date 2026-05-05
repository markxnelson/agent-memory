from __future__ import annotations

import importlib
import unittest

from typer.testing import CliRunner

from agent_memory_demo import __version__
from agent_memory_demo.cli import app


class SmokeTest(unittest.TestCase):
    def test_cli_help_renders(self) -> None:
        result = CliRunner().invoke(app, ["--help"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn("Run the Oracle AI Agent Memory demo", result.output)

    def test_cli_version_renders(self) -> None:
        result = CliRunner().invoke(app, ["--version"])

        self.assertEqual(result.exit_code, 0)
        self.assertIn(__version__, result.output)

    def test_public_modules_import(self) -> None:
        for module_name in (
            "agent_memory_demo.agent",
            "agent_memory_demo.cli",
            "agent_memory_demo.config",
            "agent_memory_demo.container",
            "agent_memory_demo.demo",
            "agent_memory_demo.inspect",
            "agent_memory_demo.memory",
            "agent_memory_demo.schema",
            "agent_memory_demo.seed",
            "agent_memory_demo.tools",
        ):
            with self.subTest(module_name=module_name):
                importlib.import_module(module_name)


if __name__ == "__main__":
    unittest.main()
