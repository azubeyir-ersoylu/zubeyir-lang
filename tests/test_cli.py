"""End-to-end tests of ``python -m zubeyir`` as a real process."""

import os
import tempfile
import unittest

from support import REPO_ROOT, run_cli


class FileRunnerTests(unittest.TestCase):
    def setUp(self):
        # Keep scratch files inside the repository (git-ignored), never in
        # the system temp folder.
        self._dir = tempfile.TemporaryDirectory(dir=REPO_ROOT, prefix=".test-tmp-")
        self.addCleanup(self._dir.cleanup)

    def write(self, source: str) -> str:
        path = os.path.join(self._dir.name, "program.zb")
        with open(path, "w", encoding="utf-8") as file:
            file.write(source)
        return path

    def test_runs_a_file(self):
        result = run_cli(self.write('print "hi";\nprint 1 + 1;\n'))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "hi\n2\n")
        self.assertEqual(result.stderr, "")

    def test_syntax_error_exits_65(self):
        result = run_cli(self.write("print 1;\nprint (2;\n"))
        self.assertEqual(result.returncode, 65)
        self.assertEqual(result.stdout, "")
        self.assertIn("[line 2] Error at ';': Expect ')' after expression.", result.stderr)

    def test_scanner_error_exits_65(self):
        result = run_cli(self.write("var a = 1;\nvar b = ~;\n"))
        self.assertEqual(result.returncode, 65)
        self.assertIn("[line 2] Error: Unexpected character '~'.", result.stderr)

    def test_resolver_error_exits_65(self):
        result = run_cli(self.write("print 1;\nreturn;\n"))
        self.assertEqual(result.returncode, 65)
        self.assertEqual(result.stdout, "")
        self.assertIn("[line 2] Error at 'return': Can't return from top-level code.",
                      result.stderr)

    def test_runtime_error_exits_70(self):
        result = run_cli(self.write('print "start";\nprint 1 / 0;\nprint "never";\n'))
        self.assertEqual(result.returncode, 70)
        self.assertEqual(result.stdout, "start\n")
        self.assertEqual(result.stderr, "[line 2] Runtime error: Division by zero.\n")

    def test_deep_recursion_reports_stack_overflow_without_traceback(self):
        result = run_cli(self.write("fun down(n) {\n  return down(n + 1);\n}\ndown(0);\n"))
        self.assertEqual(result.returncode, 70)
        self.assertEqual(result.stderr, "[line 2] Runtime error: Stack overflow.\n")
        self.assertNotIn("Traceback", result.stderr)

    def test_raised_recursion_limit_allows_deeper_programs(self):
        source = "fun sum(n) { if (n == 0) return 0; return n + sum(n - 1); }\nprint sum(500);\n"
        result = run_cli(self.write(source))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "125250\n")

    def test_deep_nesting_in_source_is_a_syntax_error(self):
        result = run_cli(self.write("print " + "(" * 20000 + "1" + ")" * 20000 + ";\n"))
        self.assertEqual(result.returncode, 65)
        self.assertIn("Code is nested too deeply.", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_utf8_source_and_output(self):
        result = run_cli(self.write('print "Zübeyir çalışıyor";\n'))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Zübeyir çalışıyor\n")


class UsageTests(unittest.TestCase):
    def test_too_many_arguments_exits_64(self):
        result = run_cli("a.zb", "b.zb")
        self.assertEqual(result.returncode, 64)
        self.assertIn("Usage: python -m zubeyir [script.zb]", result.stderr)

    def test_missing_file_exits_64(self):
        result = run_cli("does-not-exist.zb")
        self.assertEqual(result.returncode, 64)
        self.assertIn("Could not read 'does-not-exist.zb'", result.stderr)


class ReplTests(unittest.TestCase):
    def test_repl_keeps_state_between_lines(self):
        result = run_cli(stdin="var a = 2;\nprint a * 21;\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("42", result.stdout.splitlines()[-2])

    def test_repl_survives_errors(self):
        result = run_cli(stdin='print nope;\nprint "still alive";\nprint (;\nprint 40 + 2;\n')
        self.assertEqual(result.returncode, 0)
        self.assertIn("still alive", result.stdout)
        self.assertIn("42", result.stdout)
        self.assertIn("[line 1] Runtime error: Undefined variable 'nope'.", result.stderr)
        self.assertIn("[line 1] Error at ';': Expect expression.", result.stderr)

    def test_repl_survives_stack_overflow(self):
        result = run_cli(stdin="fun f() { f(); }\nf();\nprint \"ok\";\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Stack overflow.", result.stderr)
        self.assertIn("ok", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_repl_reads_multiline_entries(self):
        source = "fun add(a, b) {\n  return a + b;\n}\nprint add(1, 2);\n"
        result = run_cli(stdin=source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertIn("...", result.stdout)
        self.assertIn("3", result.stdout)

    def test_repl_blank_line_ends_an_incomplete_entry(self):
        result = run_cli(stdin="print 1\n\nprint 5;\n")
        self.assertEqual(result.returncode, 0)
        self.assertIn("[line 1] Error at end: Expect ';' after value.", result.stderr)
        self.assertIn("5", result.stdout)

    def test_repl_exits_cleanly_on_end_of_input(self):
        result = run_cli(stdin="")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Zubeyir", result.stdout)


if __name__ == "__main__":
    unittest.main()
