import unittest

from support import ZubeyirTestCase

from zubeyir.session import EXIT_OK, EXIT_RUNTIME_ERROR, Session
import io


class FunctionTests(ZubeyirTestCase):
    def test_call_and_return(self):
        self.assert_prints("fun add(a, b) { return a + b; } print add(2, 3);", "5")

    def test_missing_return_gives_nil(self):
        self.assert_prints("fun f() {} print f();", "nil")

    def test_bare_return_gives_nil(self):
        self.assert_prints("fun f() { return; print \"unreachable\"; } print f();", "nil")

    def test_return_from_inside_loop(self):
        self.assert_prints(
            """
            fun firstOver(limit) {
              var i = 0;
              while (true) {
                if (i > limit) return i;
                i = i + 1;
              }
            }
            print firstOver(3);
            """,
            "4",
        )

    def test_recursion(self):
        self.assert_prints(
            "fun fib(n) { if (n < 2) return n; return fib(n - 1) + fib(n - 2); } print fib(15);",
            "610",
        )

    def test_functions_are_values(self):
        self.assert_prints(
            """
            fun twice(f, x) { return f(f(x)); }
            fun inc(x) { return x + 1; }
            var g = inc;
            print twice(g, 5);
            """,
            "7",
        )

    def test_printing_functions(self):
        self.assert_prints("fun hello() {} print hello; print len;", "<fn hello>", "<native fn len>")


class ClosureTests(ZubeyirTestCase):
    def test_counter(self):
        self.assert_prints(
            """
            fun makeCounter() {
              var count = 0;
              fun increment() { count = count + 1; return count; }
              return increment;
            }
            var a = makeCounter();
            var b = makeCounter();
            print a(); print a(); print b(); print a();
            """,
            "1", "2", "1", "3",
        )

    def test_closures_share_captured_variable(self):
        self.assert_prints(
            """
            var get; var set;
            {
              var value = "start";
              fun g() { return value; }
              fun s(v) { value = v; }
              get = g; set = s;
            }
            set("changed");
            print get();
            """,
            "changed",
        )

    def test_closure_captures_parameter(self):
        self.assert_prints(
            "fun adder(n) { fun add(x) { return x + n; } return add; } print adder(10)(5);",
            "15",
        )


class CallErrorTests(ZubeyirTestCase):
    def test_too_few_arguments(self):
        self.assert_runtime_error(
            "fun f(a, b) {}\nf(1);", "Expected 2 arguments but got 1.", 2
        )

    def test_too_many_arguments(self):
        self.assert_runtime_error("fun f(a) {}\nf(1, 2);", "Expected 1 argument but got 2.", 2)

    def test_native_function_argument_count(self):
        self.assert_runtime_error("len();", "Expected 1 argument but got 0.", 1)
        self.assert_runtime_error("append([1]);", "Expected 2 arguments but got 1.", 1)
        self.assert_runtime_error("clock(1);", "Expected 0 arguments but got 1.", 1)

    def test_calling_non_functions(self):
        for callee in ('"text"', "nil", "1", "true", "[1]"):
            with self.subTest(callee=callee):
                self.assert_runtime_error(
                    f"{callee}();", "Can only call functions and classes.", 1
                )

    def test_calling_an_instance(self):
        self.assert_runtime_error(
            "class A {}\nvar a = A();\na();", "Can only call functions and classes.", 3
        )


class StackOverflowTests(ZubeyirTestCase):
    def test_unbounded_recursion_is_a_runtime_error(self):
        result = self.assert_runtime_error(
            "fun forever(n) {\n  return forever(n + 1);\n}\nforever(0);",
            "Stack overflow.",
            2,
        )
        self.assertNotIn("Traceback", result.err)

    def test_mutual_recursion_overflow(self):
        result = self.run_zb("fun ping() { pong(); }\nfun pong() { ping(); }\nping();")
        self.assertEqual(result.status, EXIT_RUNTIME_ERROR)
        # Either function may be the one that goes one call too deep.
        self.assertIn(
            result.err.strip(),
            ["[line 1] Runtime error: Stack overflow.", "[line 2] Runtime error: Stack overflow."],
        )

    def test_session_still_works_after_overflow(self):
        out, err = io.StringIO(), io.StringIO()
        session = Session(out, err)
        status = session.run("var x = 1; fun f() { return f(); } f();")
        self.assertEqual(status, EXIT_RUNTIME_ERROR)
        self.assertEqual(session.run("print x + 1;"), EXIT_OK)
        self.assertEqual(out.getvalue(), "2\n")

    def test_moderate_recursion_still_works(self):
        self.assert_prints(
            "fun sum(n) { if (n == 0) return 0; return n + sum(n - 1); } print sum(50);", "1275"
        )


class ClockTests(ZubeyirTestCase):
    def test_clock_returns_increasing_numbers(self):
        self.assert_prints(
            """
            var start = clock();
            var total = 0;
            for (var i = 0; i < 100; i = i + 1) total = total + i;
            var end = clock();
            print start >= 0;
            print end >= start;
            print end - start == end - start;
            """,
            "true", "true", "true",
        )


if __name__ == "__main__":
    unittest.main()
