import unittest

from zubeyir.environment import Environment
from zubeyir.errors import ZbRuntimeError


class EnvironmentTests(unittest.TestCase):
    def test_define_and_get(self):
        env = Environment()
        env.define("a", 1.0)
        self.assertEqual(env.get("a", 1), 1.0)

    def test_lookup_walks_enclosing_scopes(self):
        outer = Environment()
        outer.define("a", "outer")
        inner = Environment(outer)
        self.assertEqual(inner.get("a", 1), "outer")

    def test_inner_definition_shadows_outer(self):
        outer = Environment()
        outer.define("a", "outer")
        inner = Environment(outer)
        inner.define("a", "inner")
        self.assertEqual(inner.get("a", 1), "inner")
        self.assertEqual(outer.get("a", 1), "outer")

    def test_assign_updates_the_scope_that_owns_the_name(self):
        outer = Environment()
        outer.define("a", 1.0)
        inner = Environment(outer)
        inner.assign("a", 2.0, 1)
        self.assertEqual(outer.values["a"], 2.0)
        self.assertNotIn("a", inner.values)

    def test_resolved_access_by_distance(self):
        g = Environment()
        middle = Environment(g)
        inner = Environment(middle)
        middle.define("x", "m")
        self.assertEqual(inner.get_at(1, "x"), "m")
        inner.assign_at(1, "x", "changed")
        self.assertEqual(middle.values["x"], "changed")
        self.assertIs(inner.ancestor(2), g)

    def test_undefined_variable_errors_carry_line(self):
        env = Environment()
        with self.assertRaises(ZbRuntimeError) as ctx:
            env.get("missing", 7)
        self.assertEqual(ctx.exception.line, 7)
        self.assertEqual(ctx.exception.message, "Undefined variable 'missing'.")
        with self.assertRaises(ZbRuntimeError):
            env.assign("missing", 1.0, 8)


if __name__ == "__main__":
    unittest.main()
