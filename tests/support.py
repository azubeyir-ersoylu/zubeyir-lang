"""Shared helpers for the test suite."""

import os
import subprocess
import sys
import textwrap
import unittest

from zubeyir.session import (
    EXIT_OK,
    EXIT_RUNTIME_ERROR,
    EXIT_STATIC_ERROR,
    RunResult,
    run_source,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    """Run ``python -m zubeyir`` as a real process from the repo root."""
    return subprocess.run(
        [sys.executable, "-m", "zubeyir", *args],
        cwd=REPO_ROOT,
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )


class ZubeyirTestCase(unittest.TestCase):
    def run_zb(self, source: str) -> RunResult:
        return run_source(textwrap.dedent(source))

    def assert_prints(self, source: str, *lines: str) -> None:
        result = self.run_zb(source)
        self.assertEqual(result.err, "", "unexpected error output")
        self.assertEqual(result.status, EXIT_OK)
        self.assertEqual(result.out.splitlines(), list(lines))

    def assert_runtime_error(self, source: str, message: str, line: int) -> RunResult:
        result = self.run_zb(source)
        self.assertEqual(result.status, EXIT_RUNTIME_ERROR, result.err)
        self.assertEqual(result.err.strip(), f"[line {line}] Runtime error: {message}")
        return result

    def assert_static_error(self, source: str, message: str, line: int) -> RunResult:
        result = self.run_zb(source)
        self.assertEqual(result.status, EXIT_STATIC_ERROR, result.err)
        self.assertIn(f"[line {line}] Error", result.err)
        self.assertIn(message, result.err)
        self.assertEqual(result.out, "", "static errors must stop execution")
        return result
