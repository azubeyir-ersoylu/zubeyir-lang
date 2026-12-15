"""Environments: chains of nested scopes that map names to values."""

from typing import Any

from .errors import ZbRuntimeError


class Environment:
    __slots__ = ("values", "enclosing")

    def __init__(self, enclosing: "Environment | None" = None):
        self.values: dict[str, Any] = {}
        self.enclosing = enclosing

    def define(self, name: str, value: Any) -> None:
        self.values[name] = value

    # Resolved access: the resolver already knows how many scopes up to go.

    def ancestor(self, distance: int) -> "Environment":
        env = self
        for _ in range(distance):
            env = env.enclosing
        return env

    def get_at(self, distance: int, name: str) -> Any:
        return self.ancestor(distance).values[name]

    def assign_at(self, distance: int, name: str, value: Any) -> None:
        self.ancestor(distance).values[name] = value

    # Dynamic access: used for globals, which the resolver does not track.

    def get(self, name: str, line: int) -> Any:
        env = self
        while env is not None:
            if name in env.values:
                return env.values[name]
            env = env.enclosing
        raise ZbRuntimeError(line, f"Undefined variable '{name}'.")

    def assign(self, name: str, value: Any, line: int) -> None:
        env = self
        while env is not None:
            if name in env.values:
                env.values[name] = value
                return
            env = env.enclosing
        raise ZbRuntimeError(line, f"Undefined variable '{name}'.")
