"""Tests for the str() built-in."""

import unittest

from support import ZubeyirTestCase


class StrTests(ZubeyirTestCase):
    def test_numbers(self):
        self.assert_prints(
            "print str(5) == \"5\"; print str(3.5) == \"3.5\"; print str(-2) == \"-2\";",
            "true", "true", "true",
        )

    def test_whole_float_has_no_decimals(self):
        self.assert_prints('print str(10 / 2) == "5";', "true")

    def test_fraction_matches_print(self):
        self.assert_prints("print str(0.1 + 0.2); print 0.1 + 0.2;",
                           "0.30000000000000004", "0.30000000000000004")

    def test_nil_and_booleans(self):
        self.assert_prints(
            'print str(nil) == "nil"; print str(true) == "true"; print str(false) == "false";',
            "true", "true", "true",
        )

    def test_string_is_returned_unchanged(self):
        self.assert_prints('print str("hi") == "hi"; print len(str("hi"));', "true", "2")

    def test_list_quotes_inner_strings(self):
        # [1, "a"] is 8 characters: the quotes around a are part of the text.
        self.assert_prints('var s = str([1, "a"]); print s; print len(s);', '[1, "a"]', "8")

    def test_list_text_equals_print_output(self):
        self.assert_prints('print str([1, "a", nil, [2.5]]);', '[1, "a", nil, [2.5]]')

    def test_result_is_a_string(self):
        self.assert_prints(
            'print "Total: " + str(42); print str(123) + str(4); print len(str(1000));',
            "Total: 42", "1234", "4",
        )

    def test_functions_classes_and_instances(self):
        self.assert_prints(
            "fun f() {} class A {} print str(f); print str(A); print str(A()); print str(len);",
            "<fn f>", "<class A>", "<A instance>", "<native fn len>",
        )

    def test_list_that_contains_itself(self):
        self.assert_prints("var l = [1]; append(l, l); print str(l);", "[1, [...]]")

    def test_str_does_not_change_its_argument(self):
        self.assert_prints("var l = [1]; var s = str(l); append(l, 2); print s; print l;",
                           "[1]", "[1, 2]")


class StrErrorTests(ZubeyirTestCase):
    def test_no_arguments(self):
        self.assert_runtime_error("print 1;\nstr();", "Expected 1 argument but got 0.", 2)

    def test_too_many_arguments(self):
        self.assert_runtime_error("str(1, 2);", "Expected 1 argument but got 2.", 1)

    def test_number_plus_string_still_needs_str(self):
        self.assert_runtime_error(
            'print "Total: " + 42;', "Operands of '+' must be two numbers or two strings.", 1
        )

    def test_deeply_nested_list_is_a_stack_overflow_not_a_crash(self):
        result = self.assert_runtime_error(
            "var l = [];\nfor (var i = 0; i < 5000; i = i + 1) l = [l];\nvar s = str(l);",
            "Stack overflow.",
            3,
        )
        self.assertNotIn("Traceback", result.err)

    def test_str_can_be_shadowed_like_any_global(self):
        self.assert_prints('fun str(x) { return "mine"; } print str(1);', "mine")


if __name__ == "__main__":
    unittest.main()
