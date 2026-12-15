"""Expressions, statements, scoping and the runtime errors around them."""

import unittest

from support import ZubeyirTestCase


class ValueAndPrintTests(ZubeyirTestCase):
    def test_whole_numbers_print_without_decimals(self):
        self.assert_prints("print 3.0; print 10 / 2; print 0;", "3", "5", "0")

    def test_fractions_print_with_decimals(self):
        self.assert_prints("print 2.5; print 1 / 4; print -0.5;", "2.5", "0.25", "-0.5")

    def test_nil_and_booleans(self):
        self.assert_prints("print nil; print true; print false;", "nil", "true", "false")

    def test_strings(self):
        self.assert_prints('print "hello";', "hello")


class OperatorTests(ZubeyirTestCase):
    def test_arithmetic_and_precedence(self):
        self.assert_prints(
            "print 1 + 2 * 3; print (1 + 2) * 3; print 10 - 4 - 3; print 7 / 2; print -(2 + 3);",
            "7", "9", "3", "3.5", "-5",
        )

    def test_string_concatenation(self):
        self.assert_prints('print "foo" + "bar";', "foobar")

    def test_comparisons(self):
        self.assert_prints(
            "print 1 < 2; print 2 <= 2; print 3 > 4; print 4 >= 5;",
            "true", "true", "false", "false",
        )

    def test_equality_has_no_implicit_conversion(self):
        self.assert_prints(
            'print 1 == "1"; print 0 == false; print nil == false; print "" == nil;',
            "false", "false", "false", "false",
        )

    def test_equality_of_same_types(self):
        self.assert_prints(
            'print 1 == 1; print "a" == "a"; print nil == nil; print true != false; print 1 != 2;',
            "true", "true", "true", "true", "true",
        )

    def test_not_operator(self):
        self.assert_prints("print !true; print !nil; print !0;", "false", "true", "false")

    def test_truthiness(self):
        self.assert_prints(
            """
            if (0) print "0 is truthy";
            if ("") print "empty string is truthy";
            if ([]) print "empty list is truthy";
            if (nil) print "unreachable"; else print "nil is falsy";
            if (false) print "unreachable"; else print "false is falsy";
            """,
            "0 is truthy",
            "empty string is truthy",
            "empty list is truthy",
            "nil is falsy",
            "false is falsy",
        )

    def test_logical_operators_return_operands(self):
        self.assert_prints(
            'print nil or "yes"; print 1 or 2; print nil and 1; print 1 and 2;',
            "yes", "1", "nil", "2",
        )

    def test_logical_operators_short_circuit(self):
        self.assert_prints(
            """
            fun loud(value) { print "evaluated"; return value; }
            print true or loud(1);
            print false and loud(2);
            print false or loud(3);
            """,
            "true",
            "false",
            "evaluated",
            "3",
        )


class OperatorErrorTests(ZubeyirTestCase):
    def test_negating_non_number(self):
        self.assert_runtime_error('print -"a";', "Operand of '-' must be a number.", 1)

    def test_adding_number_and_string(self):
        self.assert_runtime_error(
            'print 1 + "a";', "Operands of '+' must be two numbers or two strings.", 1
        )

    def test_adding_lists_is_not_allowed(self):
        self.assert_runtime_error(
            "print [1] + [2];", "Operands of '+' must be two numbers or two strings.", 1
        )

    def test_arithmetic_on_non_numbers(self):
        for op in ("-", "*", "/"):
            with self.subTest(op=op):
                self.assert_runtime_error(
                    f'print "a" {op} 1;', f"Operands of '{op}' must be numbers.", 1
                )

    def test_comparison_on_non_numbers(self):
        for op in ("<", "<=", ">", ">="):
            with self.subTest(op=op):
                self.assert_runtime_error(
                    f'print "a" {op} "b";', f"Operands of '{op}' must be numbers.", 1
                )

    def test_division_by_zero(self):
        self.assert_runtime_error("var x = 0;\nprint 10 / x;", "Division by zero.", 2)

    def test_output_before_error_is_kept(self):
        result = self.assert_runtime_error('print "first";\nprint nil * 2;',
                                           "Operands of '*' must be numbers.", 2)
        self.assertEqual(result.out, "first\n")


class VariableAndScopeTests(ZubeyirTestCase):
    def test_declaration_without_initializer_is_nil(self):
        self.assert_prints("var a; print a;", "nil")

    def test_assignment_returns_value(self):
        self.assert_prints("var a; var b; a = b = 3; print a; print b;", "3", "3")

    def test_block_scope_and_shadowing(self):
        self.assert_prints(
            """
            var a = "outer";
            {
              var a = "inner";
              print a;
            }
            print a;
            """,
            "inner",
            "outer",
        )

    def test_inner_scope_can_assign_outer_variable(self):
        self.assert_prints("var a = 1; { a = 2; } print a;", "2")

    def test_block_variable_is_gone_after_block(self):
        self.assert_runtime_error("{\n  var hidden = 1;\n}\nprint hidden;",
                                  "Undefined variable 'hidden'.", 4)

    def test_undefined_variable_read(self):
        self.assert_runtime_error("print 1;\nprint nope;", "Undefined variable 'nope'.", 2)

    def test_undefined_variable_assignment(self):
        self.assert_runtime_error("nope = 1;", "Undefined variable 'nope'.", 1)


class ControlFlowTests(ZubeyirTestCase):
    def test_if_else(self):
        self.assert_prints(
            "if (1 < 2) { print \"then\"; } else { print \"else\"; }\n"
            "if (1 > 2) { print \"then\"; } else { print \"else\"; }",
            "then",
            "else",
        )

    def test_while_loop(self):
        self.assert_prints("var i = 0; while (i < 3) { print i; i = i + 1; }", "0", "1", "2")

    def test_for_loop(self):
        self.assert_prints("for (var i = 0; i < 3; i = i + 1) { print i; }", "0", "1", "2")

    def test_for_loop_variable_is_scoped_to_the_loop(self):
        self.assert_runtime_error(
            "for (var i = 0; i < 1; i = i + 1) {}\nprint i;", "Undefined variable 'i'.", 2
        )

    def test_for_loop_with_outside_variable(self):
        self.assert_prints("var i = 5; for (; i < 7;) { print i; i = i + 1; }", "5", "6")

    def test_nested_loops(self):
        self.assert_prints(
            """
            for (var i = 0; i < 2; i = i + 1) {
              for (var j = 0; j < 2; j = j + 1) {
                print i * 10 + j;
              }
            }
            """,
            "0", "1", "10", "11",
        )


if __name__ == "__main__":
    unittest.main()
