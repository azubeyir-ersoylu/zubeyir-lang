"""Runtime values: functions, classes, instances, and value helpers.

Zubeyir values map onto Python values like this:

    nil -> None        true/false -> bool      number -> float
    string -> str      list -> list            function -> ZbFunction / NativeFunction
    class -> ZbClass   instance -> ZbInstance
"""

from typing import TYPE_CHECKING, Any, Callable

from . import nodes as n
from .environment import Environment
from .errors import ZbRuntimeError

if TYPE_CHECKING:  # pragma: no cover
    from .interpreter import Interpreter


class NativeError(Exception):
    """Raised by a built-in function; the interpreter adds the line number."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ZbCallable:
    """Anything that can be called with ``()``."""

    def arity(self) -> int:
        raise NotImplementedError

    def call(self, interpreter: "Interpreter", args: list[Any]) -> Any:
        raise NotImplementedError


class NativeFunction(ZbCallable):
    def __init__(self, name: str, arity: int, fn: Callable[[list[Any]], Any]):
        self.name = name
        self._arity = arity
        self._fn = fn

    def arity(self) -> int:
        return self._arity

    def call(self, interpreter, args):
        return self._fn(args)

    def __str__(self) -> str:
        return f"<native fn {self.name}>"


class ZbFunction(ZbCallable):
    def __init__(self, declaration: n.Function, closure: Environment, is_initializer: bool):
        self.declaration = declaration
        self.closure = closure
        self.is_initializer = is_initializer

    def arity(self) -> int:
        return len(self.declaration.params)

    def bind(self, instance: "ZbInstance") -> "ZbFunction":
        """Return a copy of this method with ``this`` bound to ``instance``."""
        env = Environment(self.closure)
        env.define("this", instance)
        return ZbFunction(self.declaration, env, self.is_initializer)

    def call(self, interpreter, args):
        env = Environment(self.closure)
        for name, value in zip(self.declaration.params, args):
            env.define(name, value)
        signal = interpreter.execute_block(self.declaration.body, env)
        if self.is_initializer:
            # init() always hands back the instance, even after "return;".
            return self.closure.values["this"]
        return None if signal is None else signal.value

    def __str__(self) -> str:
        return f"<fn {self.declaration.name}>"


class ZbClass(ZbCallable):
    def __init__(self, name: str, superclass: "ZbClass | None", methods: dict[str, ZbFunction]):
        self.name = name
        self.superclass = superclass
        self.methods = methods

    def find_method(self, name: str) -> ZbFunction | None:
        klass = self
        while klass is not None:
            method = klass.methods.get(name)
            if method is not None:
                return method
            klass = klass.superclass
        return None

    def arity(self) -> int:
        init = self.find_method("init")
        return 0 if init is None else init.arity()

    def call(self, interpreter, args):
        instance = ZbInstance(self)
        init = self.find_method("init")
        if init is not None:
            init.bind(instance).call(interpreter, args)
        return instance

    def __str__(self) -> str:
        return f"<class {self.name}>"


class ZbInstance:
    def __init__(self, klass: ZbClass):
        self.klass = klass
        self.fields: dict[str, Any] = {}

    def get(self, name: str, line: int) -> Any:
        # Fields shadow methods.
        if name in self.fields:
            return self.fields[name]
        method = self.klass.find_method(name)
        if method is not None:
            return method.bind(self)
        raise ZbRuntimeError(line, f"Undefined property '{name}'.")

    def set(self, name: str, value: Any) -> None:
        self.fields[name] = value

    def __str__(self) -> str:
        return f"<{self.klass.name} instance>"


# -- value helpers -------------------------------------------------------


def is_truthy(value: Any) -> bool:
    """nil and false are falsy; everything else (including 0 and "") is truthy."""
    return value is not None and value is not False


def is_equal(a: Any, b: Any) -> bool:
    """Equality without implicit conversion. Lists compare by identity."""
    if type(a) is not type(b):
        return False
    if type(a) is list:
        return a is b
    return a == b


def stringify(value: Any) -> str:
    """Turn a value into the text ``print`` shows."""
    return _stringify(value, set(), top=True)


def _stringify(value: Any, seen: set[int], top: bool) -> str:
    if value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if type(value) is float:
        return str(int(value)) if value.is_integer() else repr(value)
    if type(value) is str:
        # Inside a list, quote strings so ["1"] and [1] look different.
        return value if top else f'"{value}"'
    if type(value) is list:
        if id(value) in seen:
            return "[...]"  # a list that contains itself
        seen.add(id(value))
        inner = ", ".join(_stringify(item, seen, top=False) for item in value)
        seen.discard(id(value))
        return f"[{inner}]"
    return str(value)
