import unittest

from zubeyir.scanner import Scanner
from zubeyir.tokens import TokenType as T


def scan(source):
    scanner = Scanner(source)
    tokens = scanner.scan_tokens()
    return tokens, scanner.errors


def kinds(source):
    tokens, errors = scan(source)
    assert not errors, errors
    return [token.type for token in tokens]


class ScannerTests(unittest.TestCase):
    def test_empty_source_gives_only_eof(self):
        self.assertEqual(kinds(""), [T.EOF])

    def test_single_character_tokens(self):
        self.assertEqual(
            kinds("(){}[],.-+;*/"),
            [
                T.LEFT_PAREN, T.RIGHT_PAREN, T.LEFT_BRACE, T.RIGHT_BRACE,
                T.LEFT_BRACKET, T.RIGHT_BRACKET, T.COMMA, T.DOT, T.MINUS,
                T.PLUS, T.SEMICOLON, T.STAR, T.SLASH, T.EOF,
            ],
        )

    def test_one_and_two_character_operators(self):
        self.assertEqual(
            kinds("! != = == < <= > >="),
            [
                T.BANG, T.BANG_EQUAL, T.EQUAL, T.EQUAL_EQUAL,
                T.LESS, T.LESS_EQUAL, T.GREATER, T.GREATER_EQUAL, T.EOF,
            ],
        )

    def test_keywords(self):
        source = "and class else false for fun if nil or print return super this true var while"
        self.assertEqual(
            kinds(source),
            [
                T.AND, T.CLASS, T.ELSE, T.FALSE, T.FOR, T.FUN, T.IF, T.NIL, T.OR,
                T.PRINT, T.RETURN, T.SUPER, T.THIS, T.TRUE, T.VAR, T.WHILE, T.EOF,
            ],
        )

    def test_identifiers_that_contain_keywords_stay_identifiers(self):
        tokens, _ = scan("orchid _private var2 classy")
        self.assertEqual([t.type for t in tokens[:-1]], [T.IDENTIFIER] * 4)
        self.assertEqual([t.lexeme for t in tokens[:-1]], ["orchid", "_private", "var2", "classy"])

    def test_numbers_are_floats(self):
        tokens, _ = scan("123 3.14 0")
        self.assertEqual([t.literal for t in tokens[:-1]], [123.0, 3.14, 0.0])
        self.assertTrue(all(type(t.literal) is float for t in tokens[:-1]))

    def test_trailing_dot_is_not_part_of_number(self):
        tokens, _ = scan("5.")
        self.assertEqual([t.type for t in tokens], [T.NUMBER, T.DOT, T.EOF])
        self.assertEqual(tokens[0].literal, 5.0)

    def test_string_literal_value_excludes_quotes(self):
        tokens, _ = scan('"hello world"')
        self.assertEqual(tokens[0].type, T.STRING)
        self.assertEqual(tokens[0].literal, "hello world")

    def test_comments_are_ignored(self):
        self.assertEqual(kinds("1 // a comment ( { \n 2"), [T.NUMBER, T.NUMBER, T.EOF])

    def test_slash_alone_is_division(self):
        self.assertEqual(kinds("6 / 3"), [T.NUMBER, T.SLASH, T.NUMBER, T.EOF])

    def test_line_numbers(self):
        tokens, _ = scan("a\nb\n\nc")
        self.assertEqual([t.line for t in tokens], [1, 2, 4, 4])

    def test_multiline_string_keeps_its_start_line_and_counts_lines(self):
        tokens, _ = scan('"one\ntwo"\nx')
        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[0].literal, "one\ntwo")
        self.assertEqual(tokens[1].line, 3)

    def test_unexpected_character_reports_line(self):
        _, errors = scan("var a = 1;\nvar b = @;")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 2)
        self.assertEqual(str(errors[0]), "[line 2] Error: Unexpected character '@'.")

    def test_scanner_reports_every_error(self):
        _, errors = scan("@\n#\n$")
        self.assertEqual([e.line for e in errors], [1, 2, 3])

    def test_unterminated_string(self):
        _, errors = scan('print 1;\nprint "oops;')
        self.assertEqual(len(errors), 1)
        self.assertEqual(str(errors[0]), "[line 2] Error: Unterminated string.")


if __name__ == "__main__":
    unittest.main()
