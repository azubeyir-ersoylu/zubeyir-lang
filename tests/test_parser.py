import unittest

from zubeyir.nodes import dump
from zubeyir.parser import Parser
from zubeyir.scanner import Scanner


def parse(source):
    parser = Parser(Scanner(source).scan_tokens())
    statements = parser.parse()
    return statements, parser.errors


def tree(source):
    statements, errors = parse(source)
    assert not errors, [str(e) for e in errors]
    return " ".join(dump(stmt) for stmt in statements)


def expr(source):
    """Dump the expression inside a single expression statement."""
    statements, errors = parse(source + ";")
    assert not errors, [str(e) for e in errors]
    return dump(statements[0].expression)


def error_messages(source):
    _, errors = parse(source)
    return [str(e) for e in errors]


class ExpressionParsingTests(unittest.TestCase):
    def test_literals(self):
        self.assertEqual(expr("1"), "(Literal 1)")
        self.assertEqual(expr('"hi"'), "(Literal 'hi')")
        self.assertEqual(expr("true"), "(Literal True)")
        self.assertEqual(expr("nil"), "(Literal None)")

    def test_multiplication_binds_tighter_than_addition(self):
        self.assertEqual(
            expr("1 + 2 * 3"),
            "(Binary (Literal 1) '+' (Binary (Literal 2) '*' (Literal 3)))",
        )

    def test_binary_operators_are_left_associative(self):
        self.assertEqual(
            expr("1 - 2 - 3"),
            "(Binary (Binary (Literal 1) '-' (Literal 2)) '-' (Literal 3))",
        )

    def test_grouping_overrides_precedence(self):
        self.assertEqual(
            expr("(1 + 2) * 3"),
            "(Binary (Grouping (Binary (Literal 1) '+' (Literal 2))) '*' (Literal 3))",
        )

    def test_unary(self):
        self.assertEqual(expr("!-x"), "(Unary '!' (Unary '-' (Variable 'x')))")

    def test_comparison_binds_tighter_than_equality(self):
        self.assertEqual(
            expr("a < b == c"),
            "(Binary (Binary (Variable 'a') '<' (Variable 'b')) '==' (Variable 'c'))",
        )

    def test_and_binds_tighter_than_or(self):
        self.assertEqual(
            expr("a or b and c"),
            "(Logical (Variable 'a') 'or' (Logical (Variable 'b') 'and' (Variable 'c')))",
        )

    def test_assignment_is_right_associative(self):
        self.assertEqual(expr("a = b = 1"), "(Assign 'a' (Assign 'b' (Literal 1)))")

    def test_calls_and_property_access_chain(self):
        self.assertEqual(
            expr("a.b(1)(2).c"),
            "(Get (Call (Call (Get (Variable 'a') 'b') [(Literal 1)]) [(Literal 2)]) 'c')",
        )

    def test_property_assignment(self):
        self.assertEqual(expr("a.b = 1"), "(Set (Variable 'a') 'b' (Literal 1))")

    def test_list_literals(self):
        self.assertEqual(expr("[]"), "(ListLiteral [])")
        self.assertEqual(
            expr("[1, [2]]"),
            "(ListLiteral [(Literal 1) (ListLiteral [(Literal 2)])])",
        )

    def test_index_read_and_nested_index(self):
        self.assertEqual(
            expr("a[0][1]"),
            "(Index (Index (Variable 'a') (Literal 0)) (Literal 1))",
        )

    def test_index_assignment(self):
        self.assertEqual(
            expr("a[i + 1] = 5"),
            "(IndexSet (Variable 'a') (Binary (Variable 'i') '+' (Literal 1)) (Literal 5))",
        )

    def test_index_assignment_through_property(self):
        self.assertEqual(
            expr("obj.items[0] = 1"),
            "(IndexSet (Get (Variable 'obj') 'items') (Literal 0) (Literal 1))",
        )

    def test_this_and_super(self):
        self.assertEqual(expr("this.x"), "(Get (This) 'x')")
        self.assertEqual(expr("super.init(1)"), "(Call (Super 'init') [(Literal 1)])")


class StatementParsingTests(unittest.TestCase):
    def test_print_and_var(self):
        self.assertEqual(
            tree("var a = 1; var b; print a;"),
            "(Var 'a' (Literal 1)) (Var 'b' None) (Print (Variable 'a'))",
        )

    def test_block(self):
        self.assertEqual(
            tree("{ var a; print a; }"),
            "(Block [(Var 'a' None) (Print (Variable 'a'))])",
        )

    def test_if_else(self):
        self.assertEqual(
            tree("if (a) print 1; else print 2;"),
            "(If (Variable 'a') (Print (Literal 1)) (Print (Literal 2)))",
        )

    def test_else_belongs_to_nearest_if(self):
        self.assertEqual(
            tree("if (a) if (b) print 1; else print 2;"),
            "(If (Variable 'a') (If (Variable 'b') (Print (Literal 1)) (Print (Literal 2))) None)",
        )

    def test_while(self):
        self.assertEqual(tree("while (x) x = x;"),
                         "(While (Variable 'x') (ExpressionStmt (Assign 'x' (Variable 'x'))))")

    def test_for_loop_becomes_while_loop(self):
        self.assertEqual(
            tree("for (var i = 0; i < 3; i = i + 1) print i;"),
            "(Block [(Var 'i' (Literal 0)) "
            "(While (Binary (Variable 'i') '<' (Literal 3)) "
            "(Block [(Print (Variable 'i')) "
            "(ExpressionStmt (Assign 'i' (Binary (Variable 'i') '+' (Literal 1))))]))])",
        )

    def test_for_loop_with_empty_clauses(self):
        self.assertEqual(tree("for (;;) print 1;"), "(While (Literal True) (Print (Literal 1)))")

    def test_function_declaration(self):
        self.assertEqual(
            tree("fun add(a, b) { return a + b; }"),
            "(Function 'add' ['a' 'b'] [(Return (Binary (Variable 'a') '+' (Variable 'b')))])",
        )

    def test_return_without_value(self):
        self.assertEqual(tree("fun f() { return; }"), "(Function 'f' [] [(Return None)])")

    def test_class_with_superclass_and_methods(self):
        self.assertEqual(
            tree("class B < A { init() {} go(x) { print x; } }"),
            "(Class 'B' (Variable 'A') [(Function 'init' [] []) "
            "(Function 'go' ['x'] [(Print (Variable 'x'))])])",
        )

    def test_nodes_record_line_numbers(self):
        statements, _ = parse("var a = 1;\n\nprint\n  a + 2;")
        self.assertEqual(statements[0].line, 1)
        self.assertEqual(statements[1].line, 3)
        self.assertEqual(statements[1].expression.line, 4)


class ParserErrorTests(unittest.TestCase):
    def test_missing_semicolon(self):
        self.assertEqual(
            error_messages("print 1\nprint 2;"),
            ["[line 2] Error at 'print': Expect ';' after value."],
        )

    def test_error_at_end_of_input(self):
        self.assertEqual(error_messages("print 1"), ["[line 1] Error at end: Expect ';' after value."])

    def test_error_at_end_uses_last_line_with_code(self):
        self.assertEqual(
            error_messages("var a = 1;\nprint a\n\n\n"),
            ["[line 2] Error at end: Expect ';' after value."],
        )

    def test_expect_expression(self):
        self.assertEqual(error_messages("print ;"), ["[line 1] Error at ';': Expect expression."])

    def test_invalid_assignment_target(self):
        self.assertEqual(
            error_messages("var a;\n1 + a = 2;"),
            ["[line 2] Error at '=': Invalid assignment target."],
        )

    def test_unclosed_list_literal(self):
        self.assertEqual(
            error_messages("var a = [1, 2;"),
            ["[line 1] Error at ';': Expect ']' after list elements."],
        )

    def test_unclosed_index(self):
        self.assertEqual(error_messages("a[0;"), ["[line 1] Error at ';': Expect ']' after index."])

    def test_unclosed_block(self):
        self.assertEqual(error_messages("{ print 1;"), ["[line 1] Error at end: Expect '}' after block."])

    def test_recovers_and_reports_several_errors(self):
        messages = error_messages("var = 1;\nprint 2;\nvar b = ;\nprint 3;")
        self.assertEqual(
            messages,
            [
                "[line 1] Error at '=': Expect variable name.",
                "[line 3] Error at ';': Expect expression.",
            ],
        )

    def test_deep_nesting_is_reported_not_crashed(self):
        source = "print " + "(" * 5000 + "1" + ")" * 5000 + ";"
        statements, errors = parse(source)
        self.assertEqual(len(errors), 1)
        self.assertIn("Code is nested too deeply.", str(errors[0]))


if __name__ == "__main__":
    unittest.main()
