"""Scanner: turns source text into a flat list of tokens.

The scanner never stops at the first problem. It records every error in
``errors`` and keeps going, so the user sees all lexical mistakes at once.
"""

from .errors import ZbSyntaxError
from .tokens import KEYWORDS, Token, TokenType as T

_SINGLE_CHAR = {
    "(": T.LEFT_PAREN,
    ")": T.RIGHT_PAREN,
    "{": T.LEFT_BRACE,
    "}": T.RIGHT_BRACE,
    "[": T.LEFT_BRACKET,
    "]": T.RIGHT_BRACKET,
    ",": T.COMMA,
    ".": T.DOT,
    "-": T.MINUS,
    "+": T.PLUS,
    ";": T.SEMICOLON,
    "*": T.STAR,
}

# Characters that form a different token when followed by '='.
# Maps the character to (token alone, token with '=').
_MAYBE_EQUAL = {
    "!": (T.BANG, T.BANG_EQUAL),
    "=": (T.EQUAL, T.EQUAL_EQUAL),
    "<": (T.LESS, T.LESS_EQUAL),
    ">": (T.GREATER, T.GREATER_EQUAL),
}

_WHITESPACE = (" ", "\r", "\t")


def _is_digit(c: str) -> bool:
    return "0" <= c <= "9"


def _is_alpha(c: str) -> bool:
    return ("a" <= c <= "z") or ("A" <= c <= "Z") or c == "_"


class Scanner:
    def __init__(self, source: str):
        self._source = source
        self._tokens: list[Token] = []
        self.errors: list[ZbSyntaxError] = []
        self._start = 0
        self._current = 0
        self._line = 1

    def scan_tokens(self) -> list[Token]:
        while not self._at_end():
            self._start = self._current
            self._scan_token()
        self._tokens.append(Token(T.EOF, "", None, self._line))
        return self._tokens

    # -- one token ------------------------------------------------------

    def _scan_token(self) -> None:
        c = self._advance()
        if c in _SINGLE_CHAR:
            self._add(_SINGLE_CHAR[c])
        elif c in _MAYBE_EQUAL:
            alone, with_equal = _MAYBE_EQUAL[c]
            self._add(with_equal if self._match("=") else alone)
        elif c == "/":
            if self._match("/"):
                # A line comment runs until the end of the line.
                while self._peek() != "\n" and not self._at_end():
                    self._current += 1
            else:
                self._add(T.SLASH)
        elif c in _WHITESPACE:
            pass
        elif c == "\n":
            self._line += 1
        elif c == '"':
            self._string()
        elif _is_digit(c):
            self._number()
        elif _is_alpha(c):
            self._identifier()
        else:
            self.errors.append(
                ZbSyntaxError(self._line, f"Unexpected character '{c}'.")
            )

    def _string(self) -> None:
        start_line = self._line
        while self._peek() != '"' and not self._at_end():
            if self._peek() == "\n":
                self._line += 1
            self._current += 1
        if self._at_end():
            self.errors.append(ZbSyntaxError(start_line, "Unterminated string."))
            return
        self._current += 1  # the closing quote
        value = self._source[self._start + 1 : self._current - 1]
        self._add(T.STRING, value, line=start_line)

    def _number(self) -> None:
        while _is_digit(self._peek()):
            self._current += 1
        # A fractional part needs at least one digit after the dot.
        if self._peek() == "." and _is_digit(self._peek_next()):
            self._current += 1
            while _is_digit(self._peek()):
                self._current += 1
        text = self._source[self._start : self._current]
        self._add(T.NUMBER, float(text))

    def _identifier(self) -> None:
        while _is_alpha(self._peek()) or _is_digit(self._peek()):
            self._current += 1
        text = self._source[self._start : self._current]
        self._add(KEYWORDS.get(text, T.IDENTIFIER))

    # -- helpers --------------------------------------------------------

    def _at_end(self) -> bool:
        return self._current >= len(self._source)

    def _advance(self) -> str:
        c = self._source[self._current]
        self._current += 1
        return c

    def _match(self, expected: str) -> bool:
        if self._at_end() or self._source[self._current] != expected:
            return False
        self._current += 1
        return True

    def _peek(self) -> str:
        return "\0" if self._at_end() else self._source[self._current]

    def _peek_next(self) -> str:
        nxt = self._current + 1
        return "\0" if nxt >= len(self._source) else self._source[nxt]

    def _add(self, kind: T, literal=None, line: int | None = None) -> None:
        text = self._source[self._start : self._current]
        self._tokens.append(
            Token(kind, text, literal, self._line if line is None else line)
        )
