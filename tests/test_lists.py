import unittest

from support import ZubeyirTestCase

from zubeyir.runtime import stringify


class ListTests(ZubeyirTestCase):
    def test_literals_and_printing(self):
        self.assert_prints(
            'print [1, 2, 3]; print []; print [1.5, nil, true, "a", [2, []]];',
            "[1, 2, 3]",
            "[]",
            '[1.5, nil, true, "a", [2, []]]',
        )

    def test_elements_are_evaluated_in_order(self):
        self.assert_prints(
            "fun f(x) { print x; return x; } var l = [f(1), f(2)]; print l;",
            "1", "2", "[1, 2]",
        )

    def test_read_by_index(self):
        self.assert_prints("var l = [10, 20, 30]; print l[0]; print l[2]; print l[1 + 1];",
                           "10", "30", "30")

    def test_write_by_index(self):
        self.assert_prints("var l = [1, 2, 3]; l[0] = 5; print l;", "[5, 2, 3]")

    def test_index_assignment_is_an_expression(self):
        self.assert_prints("var l = [0, 0]; print l[1] = 9; print l;", "9", "[0, 9]")

    def test_nested_lists(self):
        self.assert_prints(
            "var grid = [[1, 2], [3, 4]]; grid[1][0] = 7; print grid[1]; print grid[0][1];",
            "[7, 4]", "2",
        )

    def test_whole_number_float_index_is_accepted(self):
        self.assert_prints("var l = [1, 2]; print l[2 / 2];", "2")

    def test_len_and_append(self):
        self.assert_prints(
            "var l = []; print len(l); append(l, 1); append(l, [2]); print len(l); print l;",
            "0", "2", "[1, [2]]",
        )

    def test_append_returns_nil(self):
        self.assert_prints("print append([], 1);", "nil")

    def test_len_of_string(self):
        self.assert_prints('print len("hello"); print len("");', "5", "0")

    def test_lists_are_shared_by_reference(self):
        self.assert_prints(
            """
            var a = [1, 2];
            var b = a;
            b[0] = 100;
            append(b, 3);
            print a;
            fun clear(list) { list[0] = 0; }
            clear(a);
            print b;
            """,
            "[100, 2, 3]",
            "[0, 2, 3]",
        )

    def test_lists_compare_by_identity(self):
        self.assert_prints("var a = [1]; var b = a; print a == b; print [1] == [1];",
                           "true", "false")

    def test_list_of_instances_and_functions(self):
        self.assert_prints(
            "class A {} fun f() {} print [A(), f, A, clock];",
            "[<A instance>, <fn f>, <class A>, <native fn clock>]",
        )

    def test_list_in_field_of_instance(self):
        self.assert_prints(
            """
            class Stack {
              init() { this.items = []; }
              push(x) { append(this.items, x); }
            }
            var s = Stack();
            s.push(1); s.push(2);
            s.items[0] = 9;
            print s.items;
            """,
            "[9, 2]",
        )

    def test_iterating_with_for(self):
        self.assert_prints(
            "var l = [3, 4, 5]; var sum = 0; for (var i = 0; i < len(l); i = i + 1) sum = sum + l[i]; print sum;",
            "12",
        )

    def test_list_that_contains_itself_prints_safely(self):
        self.assert_prints("var l = [1]; append(l, l); print l;", "[1, [...]]")

    def test_stringify_formats_whole_numbers_inside_lists(self):
        self.assertEqual(stringify([1.0, 2.5, -3.0]), "[1, 2.5, -3]")


class ListErrorTests(ZubeyirTestCase):
    def test_index_out_of_range(self):
        self.assert_runtime_error(
            "var l = [1, 2, 3];\nprint l[3];",
            "List index 3 is out of range for a list of length 3.",
            2,
        )

    def test_negative_index(self):
        self.assert_runtime_error(
            "var l = [1];\nprint l[-1];", "List index -1 is out of range for a list of length 1.", 2
        )

    def test_index_into_empty_list(self):
        self.assert_runtime_error(
            "print [][0];", "List index 0 is out of range for a list of length 0.", 1
        )

    def test_fractional_index(self):
        self.assert_runtime_error("var l = [1, 2];\nprint l[0.5];",
                                  "List index must be a whole number.", 2)

    def test_non_number_index(self):
        self.assert_runtime_error('var l = [1];\nprint l["0"];', "List index must be a number.", 2)
        self.assert_runtime_error("var l = [1];\nprint l[nil];", "List index must be a number.", 2)

    def test_write_out_of_range(self):
        self.assert_runtime_error(
            "var l = [];\nl[0] = 1;", "List index 0 is out of range for a list of length 0.", 2
        )

    def test_write_with_fractional_index(self):
        self.assert_runtime_error("var l = [1];\nl[0.1] = 1;",
                                  "List index must be a whole number.", 2)

    def test_indexing_a_non_list(self):
        self.assert_runtime_error('var s = "abc";\nprint s[0];', "Only lists can be indexed.", 2)
        self.assert_runtime_error("var n = 5;\nn[0] = 1;", "Only lists can be indexed.", 2)

    def test_append_to_non_list(self):
        self.assert_runtime_error(
            'append("abc", 1);', "append() expects a list as its first argument.", 1
        )

    def test_len_of_non_list(self):
        self.assert_runtime_error("print 1;\nprint len(42);", "len() expects a list or a string.", 2)
        self.assert_runtime_error("print len(nil);", "len() expects a list or a string.", 1)

    def test_deeply_nested_list_print_is_a_runtime_error(self):
        result = self.assert_runtime_error(
            "var l = [];\nfor (var i = 0; i < 5000; i = i + 1) l = [l];\nprint l;",
            "Stack overflow.",
            3,
        )
        self.assertNotIn("Traceback", result.err)


if __name__ == "__main__":
    unittest.main()
