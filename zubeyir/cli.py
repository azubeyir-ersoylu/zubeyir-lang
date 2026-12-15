"""Command-line entry point: ``python -m zubeyir [script.zb]``."""

import sys
from typing import TextIO

from . import __version__
from .parser import Parser
from .scanner import Scanner
from .session import EXIT_OK, EXIT_STATIC_ERROR, EXIT_USAGE, Session

USAGE = "Usage: python -m zubeyir [script.zb]"

# Each Zubeyir call uses several Python frames, so the default limit (1000)
# would allow only a shallow call depth. Raise it moderately; anything
# deeper is still caught and reported as "Stack overflow."
RECURSION_LIMIT = 10_000


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    _prepare_streams()
    if sys.getrecursionlimit() < RECURSION_LIMIT:
        sys.setrecursionlimit(RECURSION_LIMIT)

    if len(args) > 1:
        sys.stderr.write(USAGE + "\n")
        return EXIT_USAGE
    try:
        if len(args) == 1:
            return run_file(args[0], sys.stdout, sys.stderr)
        return repl(sys.stdin, sys.stdout, sys.stderr)
    except KeyboardInterrupt:
        sys.stderr.write("\nInterrupted.\n")
        return 130


def run_file(path: str, out: TextIO, err: TextIO) -> int:
    try:
        with open(path, encoding="utf-8-sig") as file:
            source = file.read()
    except OSError as error:
        err.write(f"Could not read '{path}': {error.strerror}.\n{USAGE}\n")
        return EXIT_USAGE
    except UnicodeDecodeError:
        err.write(f"Could not read '{path}': the file is not valid UTF-8.\n")
        return EXIT_STATIC_ERROR
    return Session(out, err).run(source)


def repl(stdin: TextIO, out: TextIO, err: TextIO) -> int:
    """Read-eval-print loop. Errors are printed and the loop keeps going."""
    session = Session(out, err)
    out.write(
        f"Zubeyir {__version__}. Type code and press Enter. "
        "Exit with Ctrl+D (Ctrl+Z then Enter on Windows).\n"
    )
    while True:
        source = _read_entry(stdin, out)
        if source is None:
            out.write("\n")
            return EXIT_OK
        if source.strip():
            session.run(source)


def _read_entry(stdin: TextIO, out: TextIO) -> str | None:
    """Read one REPL entry.

    If the input so far is incomplete (for example an open '{'), keep
    reading lines. A blank line ends the entry either way.
    """
    out.write("> ")
    out.flush()
    source = stdin.readline()
    if not source:
        return None
    while _is_incomplete(source):
        out.write("... ")
        out.flush()
        more = stdin.readline()
        if not more or not more.strip():
            break
        source += more
    return source


def _is_incomplete(source: str) -> bool:
    """True if the code only fails because it ends too early."""
    scanner = Scanner(source)
    tokens = scanner.scan_tokens()
    if scanner.errors:
        return False
    parser = Parser(tokens)
    parser.parse()
    return bool(parser.errors) and all(e.where == " at end" for e in parser.errors)


def _prepare_streams() -> None:
    # Source files are UTF-8, so the standard streams are too, whatever the
    # platform's default code page is. Never crash on an unprintable char.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")
