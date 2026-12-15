import unittest

from support import ZubeyirTestCase

from zubeyir import nodes as n
from zubeyir.parser import Parser
from zubeyir.resolver import Resolver
from zubeyir.scanner import Scanner


def resolve(source):
    statements = Parser(Scanner(source).scan_tokens()).parse()
    resolver = Resolver()
    resolver.resolve(statements)
    return statements, resolver


class ScopeDistanceTests(unittest.TestCase):
    def test_globals_are_not_recorded(self):
        _, resolver = resolve("var a = 1; print a;")
        self.assertEqual(resolver.locals, {})
        self.assertEqual(resolver.errors, [])

    def test_local_distances(self):
        statements, resolver = resolve("{ var a = 1; { print a; } }")
        inner_print = statements[0].statements[1].statements[0]
        self.assertIsInstance(inner_print.expression, n.Variable)
        self.assertEqual(resolver.locals[inner_print.expression], 1)

    def test_parameter_resolves_to_function_scope(self):
        statements, resolver = resolve("fun f(x) { return x; }")
        returned = statements[0].body[0].value
        self.assertEqual(resolver.locals[returned], 0)


class ResolverErrorTests(ZubeyirTestCase):
    def test_return_outside_function(self):
        result = self.assert_static_error(
            'print "before";\nreturn 1;', "Can't return from top-level code.", 2
        )
        self.assertIn("at 'return'", result.err)

    def test_reading_local_in_its_own_initializer(self):
        self.assert_static_error(
            "var a = 1;\n{\n  var a = a;\n}",
            "Can't read local variable in its own initializer.",
            3,
        )

    def test_global_self_reference_is_not_a_static_error(self):
        # At top level this is just an undefined variable at runtime.
        self.assert_runtime_error("var a = a;", "Undefined variable 'a'.", 1)

    def test_this_outside_class(self):
        self.assert_static_error("print this;", "Can't use 'this' outside of a class.", 1)

    def test_this_inside_plain_function(self):
        self.assert_static_error(
            "fun f() {\n  return this;\n}", "Can't use 'this' outside of a class.", 2
        )

    def test_class_inheriting_from_itself(self):
        self.assert_static_error("class A < A {}", "A class can't inherit from itself.", 1)

    def test_super_outside_class(self):
        self.assert_static_error("super.go();", "Can't use 'super' outside of a class.", 1)

    def test_super_without_superclass(self):
        self.assert_static_error(
            "class A {\n  go() { super.go(); }\n}",
            "Can't use 'super' in a class with no superclass.",
            2,
        )

    def test_return_value_from_initializer(self):
        self.assert_static_error(
            "class A {\n  init() { return 1; }\n}",
            "Can't return a value from an initializer.",
            2,
        )

    def test_duplicate_local_variable(self):
        self.assert_static_error(
            "{\n  var a = 1;\n  var a = 2;\n}",
            "Already a variable with this name in this scope.",
            3,
        )

    def test_duplicate_parameter(self):
        self.assert_static_error(
            "fun f(a, a) {}", "Already a variable with this name in this scope.", 1
        )

    def test_globals_may_be_redeclared(self):
        self.assert_prints("var a = 1; var a = 2; print a;", "2")

    def test_all_resolver_errors_are_reported(self):
        result = self.run_zb("return;\nprint this;")
        self.assertEqual(result.status, 65)
        self.assertEqual(len(result.err.strip().splitlines()), 2)

    def test_closures_bind_lexically(self):
        # The function sees the variable that was in scope where it was
        # declared, even after a new one with the same name appears.
        self.assert_prints(
            """
            var a = "global";
            {
              fun show() { print a; }
              show();
              var a = "block";
              show();
            }
            """,
            "global",
            "global",
        )


if __name__ == "__main__":
    unittest.main()
