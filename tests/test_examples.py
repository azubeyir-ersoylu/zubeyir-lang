"""Run every program in examples/ and compare it with its expected output.

The expected output of ``examples/<name>.zb`` lives in
``examples/expected/<name>.out``.
"""

import glob
import os
import unittest

from support import REPO_ROOT, run_cli

EXAMPLES_DIR = os.path.join(REPO_ROOT, "examples")
EXPECTED_DIR = os.path.join(EXAMPLES_DIR, "expected")
REQUIRED = {"fibonacci", "closures", "classes", "lists", "inventory"}


def example_names() -> list[str]:
    paths = glob.glob(os.path.join(EXAMPLES_DIR, "*.zb"))
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in paths)


class ExampleTests(unittest.TestCase):
    def test_required_examples_exist(self):
        self.assertTrue(REQUIRED.issubset(example_names()), example_names())

    def test_every_example_produces_its_expected_output(self):
        names = example_names()
        self.assertTrue(names)
        for name in names:
            with self.subTest(example=name):
                expected_path = os.path.join(EXPECTED_DIR, f"{name}.out")
                self.assertTrue(
                    os.path.exists(expected_path), f"missing expected output for {name}"
                )
                with open(expected_path, encoding="utf-8") as file:
                    expected = file.read()
                result = run_cli(os.path.join("examples", f"{name}.zb"))
                self.assertEqual(result.stderr, "")
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout, expected)


if __name__ == "__main__":
    unittest.main()
