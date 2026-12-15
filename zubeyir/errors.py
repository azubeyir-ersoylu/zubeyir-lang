"""Error types shared by every stage of the interpreter.

Every error carries the source line it belongs to, so the user always
knows where to look.
"""


class ZbError(Exception):
    """Base class for all errors reported to a Zubeyir user."""

    def __init__(self, line: int, message: str):
        super().__init__(message)
        self.line = line
        self.message = message


class ZbSyntaxError(ZbError):
    """A static error found before the program runs.

    Raised (or collected) by the scanner, the parser and the resolver.
    ``where`` is a short location hint such as `` at 'foo'`` or `` at end``.
    """

    def __init__(self, line: int, message: str, where: str = ""):
        super().__init__(line, message)
        self.where = where

    def __str__(self) -> str:
        return f"[line {self.line}] Error{self.where}: {self.message}"


class ZbRuntimeError(ZbError):
    """An error that happens while the program is running."""

    def __str__(self) -> str:
        return f"[line {self.line}] Runtime error: {self.message}"
