"""Built-in functions available in every program: clock, len, append, str."""

import time
from typing import Any

from .runtime import NativeError, NativeFunction, stringify


def _clock(args: list[Any]) -> float:
    return time.perf_counter()


def _len(args: list[Any]) -> float:
    value = args[0]
    if type(value) is list or type(value) is str:
        return float(len(value))
    raise NativeError("len() expects a list or a string.")


def _append(args: list[Any]) -> None:
    target, value = args
    if type(target) is not list:
        raise NativeError("append() expects a list as its first argument.")
    target.append(value)
    return None


def _str(args: list[Any]) -> str:
    # Exactly the text that print would show for the same value.
    return stringify(args[0])


def make_builtins() -> list[NativeFunction]:
    return [
        NativeFunction("clock", 0, _clock),
        NativeFunction("len", 1, _len),
        NativeFunction("append", 2, _append),
        NativeFunction("str", 1, _str),
    ]
