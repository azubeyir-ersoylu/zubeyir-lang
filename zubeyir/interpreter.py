"""Tree-walking interpreter: executes the AST directly.

``execute`` returns ``None`` for a statement that completes normally, or a
``ReturnSignal`` when a ``return`` statement runs. Blocks and loops pass a
signal straight up, so ``return`` unwinds to the enclosing function call
without using Python exceptions for control flow.
"""

import sys
from typing import Any, TextIO

from . import nodes as n
from .environment import Environment
from .errors import ZbRuntimeError
from .natives import make_builtins
from .runtime import (
    NativeError,
    ZbCallable,
    ZbClass,
    ZbFunction,
    ZbInstance,
    is_equal,
    is_truthy,
    stringify,
)

STACK_OVERFLOW = "Stack overflow."


class ReturnSignal:
    __slots__ = ("value",)

    def __init__(self, value: Any):
        self.value = value


class Interpreter:
    def __init__(self, out: TextIO | None = None):
        self.out = out if out is not None else sys.stdout
        self.globals = Environment()
        self.env = self.globals
        self.locals: dict[n.Expr, int] = {}
        for native in make_builtins():
            self.globals.define(native.name, native)

        self._stmt_handlers = {
            n.ExpressionStmt: self._exec_expression,
            n.Print: self._exec_print,
            n.Var: self._exec_var,
            n.Block: self._exec_block,
            n.If: self._exec_if,
            n.While: self._exec_while,
            n.Function: self._exec_function,
            n.Return: self._exec_return,
            n.Class: self._exec_class,
        }
        self._expr_handlers = {
            n.Literal: self._eval_literal,
            n.Grouping: self._eval_grouping,
            n.Unary: self._eval_unary,
            n.Binary: self._eval_binary,
            n.Logical: self._eval_logical,
            n.Variable: self._eval_variable,
            n.Assign: self._eval_assign,
            n.Call: self._eval_call,
            n.Get: self._eval_get,
            n.Set: self._eval_set,
            n.ListLiteral: self._eval_list,
            n.Index: self._eval_index,
            n.IndexSet: self._eval_index_set,
            n.This: self._eval_this,
            n.Super: self._eval_super,
        }

    # -- entry points ---------------------------------------------------

    def add_locals(self, resolved: dict[n.Expr, int]) -> None:
        """Take the scope distances computed by the resolver."""
        self.locals.update(resolved)

    def interpret(self, statements: list[n.Stmt]) -> None:
        """Run top-level statements. Raises ZbRuntimeError on failure."""
        try:
            for stmt in statements:
                try:
                    self.execute(stmt)
                except RecursionError:
                    raise ZbRuntimeError(stmt.line, STACK_OVERFLOW) from None
        except ZbRuntimeError:
            # Leave the interpreter usable (the REPL keeps going).
            self.env = self.globals
            raise

    def execute(self, stmt: n.Stmt) -> ReturnSignal | None:
        return self._stmt_handlers[type(stmt)](stmt)

    def execute_block(self, statements: list[n.Stmt], env: Environment) -> ReturnSignal | None:
        previous = self.env
        self.env = env
        try:
            for stmt in statements:
                signal = self._stmt_handlers[type(stmt)](stmt)
                if signal is not None:
                    return signal
            return None
        finally:
            self.env = previous

    def evaluate(self, expr: n.Expr) -> Any:
        return self._expr_handlers[type(expr)](expr)

    # -- statements -----------------------------------------------------

    def _exec_expression(self, stmt: n.ExpressionStmt) -> None:
        self.evaluate(stmt.expression)

    def _exec_print(self, stmt: n.Print) -> None:
        self.out.write(stringify(self.evaluate(stmt.expression)) + "\n")

    def _exec_var(self, stmt: n.Var) -> None:
        value = None if stmt.initializer is None else self.evaluate(stmt.initializer)
        self.env.define(stmt.name, value)

    def _exec_block(self, stmt: n.Block) -> ReturnSignal | None:
        return self.execute_block(stmt.statements, Environment(self.env))

    def _exec_if(self, stmt: n.If) -> ReturnSignal | None:
        if is_truthy(self.evaluate(stmt.condition)):
            return self.execute(stmt.then_branch)
        if stmt.else_branch is not None:
            return self.execute(stmt.else_branch)
        return None

    def _exec_while(self, stmt: n.While) -> ReturnSignal | None:
        while is_truthy(self.evaluate(stmt.condition)):
            signal = self.execute(stmt.body)
            if signal is not None:
                return signal
        return None

    def _exec_function(self, stmt: n.Function) -> None:
        self.env.define(stmt.name, ZbFunction(stmt, self.env, is_initializer=False))

    def _exec_return(self, stmt: n.Return) -> ReturnSignal:
        value = None if stmt.value is None else self.evaluate(stmt.value)
        return ReturnSignal(value)

    def _exec_class(self, stmt: n.Class) -> None:
        superclass = None
        if stmt.superclass is not None:
            superclass = self.evaluate(stmt.superclass)
            if not isinstance(superclass, ZbClass):
                raise ZbRuntimeError(stmt.superclass.line, "Superclass must be a class.")

        self.env.define(stmt.name, None)
        outer = self.env
        if superclass is not None:
            # Methods of a subclass close over a scope that holds "super".
            self.env = Environment(self.env)
            self.env.define("super", superclass)

        methods = {
            method.name: ZbFunction(method, self.env, is_initializer=method.name == "init")
            for method in stmt.methods
        }
        self.env = outer
        self.env.define(stmt.name, ZbClass(stmt.name, superclass, methods))

    # -- expressions ----------------------------------------------------

    def _eval_literal(self, expr: n.Literal) -> Any:
        return expr.value

    def _eval_grouping(self, expr: n.Grouping) -> Any:
        return self.evaluate(expr.expression)

    def _eval_unary(self, expr: n.Unary) -> Any:
        operand = self.evaluate(expr.operand)
        if expr.op == "!":
            return not is_truthy(operand)
        # The only other unary operator is "-".
        if type(operand) is not float:
            raise ZbRuntimeError(expr.line, "Operand of '-' must be a number.")
        return -operand

    def _eval_binary(self, expr: n.Binary) -> Any:
        left = self.evaluate(expr.left)
        right = self.evaluate(expr.right)
        op = expr.op

        if op == "==":
            return is_equal(left, right)
        if op == "!=":
            return not is_equal(left, right)
        if op == "+":
            if type(left) is float and type(right) is float:
                return left + right
            if type(left) is str and type(right) is str:
                return left + right
            raise ZbRuntimeError(
                expr.line, "Operands of '+' must be two numbers or two strings."
            )

        if type(left) is not float or type(right) is not float:
            raise ZbRuntimeError(expr.line, f"Operands of '{op}' must be numbers.")
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise ZbRuntimeError(expr.line, "Division by zero.")
            return left / right
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
        raise AssertionError(f"unknown operator {op}")  # pragma: no cover

    def _eval_logical(self, expr: n.Logical) -> Any:
        left = self.evaluate(expr.left)
        if expr.op == "or":
            if is_truthy(left):
                return left
        elif not is_truthy(left):
            return left
        return self.evaluate(expr.right)

    def _lookup(self, name: str, expr: n.Expr) -> Any:
        distance = self.locals.get(expr)
        if distance is None:
            return self.globals.get(name, expr.line)
        return self.env.get_at(distance, name)

    def _eval_variable(self, expr: n.Variable) -> Any:
        return self._lookup(expr.name, expr)

    def _eval_assign(self, expr: n.Assign) -> Any:
        value = self.evaluate(expr.value)
        distance = self.locals.get(expr)
        if distance is None:
            self.globals.assign(expr.name, value, expr.line)
        else:
            self.env.assign_at(distance, expr.name, value)
        return value

    def _eval_call(self, expr: n.Call) -> Any:
        callee = self.evaluate(expr.callee)
        args = [self.evaluate(arg) for arg in expr.args]

        if not isinstance(callee, ZbCallable):
            raise ZbRuntimeError(expr.line, "Can only call functions and classes.")
        expected = callee.arity()
        if len(args) != expected:
            noun = "argument" if expected == 1 else "arguments"
            raise ZbRuntimeError(
                expr.line, f"Expected {expected} {noun} but got {len(args)}."
            )
        try:
            return callee.call(self, args)
        except NativeError as error:
            raise ZbRuntimeError(expr.line, error.message) from None
        except RecursionError:
            # Too many nested calls. Turn Python's error into ours, at the
            # line of the call that went one level too deep.
            raise ZbRuntimeError(expr.line, STACK_OVERFLOW) from None

    def _eval_get(self, expr: n.Get) -> Any:
        obj = self.evaluate(expr.obj)
        if isinstance(obj, ZbInstance):
            return obj.get(expr.name, expr.line)
        raise ZbRuntimeError(expr.line, "Only instances have properties.")

    def _eval_set(self, expr: n.Set) -> Any:
        obj = self.evaluate(expr.obj)
        if not isinstance(obj, ZbInstance):
            raise ZbRuntimeError(expr.line, "Only instances have fields.")
        value = self.evaluate(expr.value)
        obj.set(expr.name, value)
        return value

    def _eval_list(self, expr: n.ListLiteral) -> list:
        return [self.evaluate(element) for element in expr.elements]

    def _eval_index(self, expr: n.Index) -> Any:
        target = self.evaluate(expr.obj)
        index = self.evaluate(expr.index)
        return target[self._list_position(target, index, expr.line)]

    def _eval_index_set(self, expr: n.IndexSet) -> Any:
        target = self.evaluate(expr.obj)
        index = self.evaluate(expr.index)
        value = self.evaluate(expr.value)
        target[self._list_position(target, index, expr.line)] = value
        return value

    @staticmethod
    def _list_position(target: Any, index: Any, line: int) -> int:
        """Check a list access and return the Python index to use."""
        if type(target) is not list:
            raise ZbRuntimeError(line, "Only lists can be indexed.")
        if type(index) is not float:
            raise ZbRuntimeError(line, "List index must be a number.")
        if not index.is_integer():
            raise ZbRuntimeError(line, "List index must be a whole number.")
        position = int(index)
        if not 0 <= position < len(target):
            raise ZbRuntimeError(
                line,
                f"List index {position} is out of range for a list of length {len(target)}.",
            )
        return position

    def _eval_this(self, expr: n.This) -> Any:
        return self._lookup("this", expr)

    def _eval_super(self, expr: n.Super) -> Any:
        distance = self.locals[expr]
        superclass: ZbClass = self.env.get_at(distance, "super")
        # "this" lives in the scope just inside the one holding "super".
        instance = self.env.get_at(distance - 1, "this")
        method = superclass.find_method(expr.method)
        if method is None:
            raise ZbRuntimeError(expr.line, f"Undefined property '{expr.method}'.")
        return method.bind(instance)
