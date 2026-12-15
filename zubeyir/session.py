"""Session: runs source code through every stage and reports errors.

A session keeps one interpreter alive, so the REPL remembers variables
between lines. ``run`` returns a process exit status.
"""

import io
import sys
from dataclasses import dataclass
from typing import TextIO

from .errors import ZbError, ZbRuntimeError
from .interpreter import Interpreter
from .parser import Parser
from .resolver import Resolver
from .scanner import Scanner

EXIT_OK = 0
EXIT_USAGE = 64  # wrong command-line usage
EXIT_STATIC_ERROR = 65  # syntax or resolver error
EXIT_RUNTIME_ERROR = 70  # error while running


class Session:
    def __init__(self, out: TextIO | None = None, err: TextIO | None = None):
        self.out = out if out is not None else sys.stdout
        self.err = err if err is not None else sys.stderr
        self.interpreter = Interpreter(self.out)

    def run(self, source: str) -> int:
        scanner = Scanner(source)
        tokens = scanner.scan_tokens()
        if scanner.errors:
            return self._report(scanner.errors, EXIT_STATIC_ERROR)

        parser = Parser(tokens)
        statements = parser.parse()
        if parser.errors:
            return self._report(parser.errors, EXIT_STATIC_ERROR)

        resolver = Resolver()
        if resolver.resolve(statements):
            return self._report(resolver.errors, EXIT_STATIC_ERROR)

        self.interpreter.add_locals(resolver.locals)
        try:
            self.interpreter.interpret(statements)
        except ZbRuntimeError as error:
            return self._report([error], EXIT_RUNTIME_ERROR)
        return EXIT_OK

    def _report(self, errors: list[ZbError], status: int) -> int:
        self.out.flush()
        for error in errors:
            self.err.write(f"{error}\n")
        self.err.flush()
        return status


@dataclass
class RunResult:
    status: int
    out: str
    err: str


def run_source(source: str) -> RunResult:
    """Run a program in a fresh session and capture what it prints."""
    out, err = io.StringIO(), io.StringIO()
    status = Session(out, err).run(source)
    return RunResult(status, out.getvalue(), err.getvalue())
