"""Resolver: a static pass over the AST that runs before the interpreter.

It does two jobs:

1. Scope resolution. For every variable use inside a local scope it works
   out how many scopes up the variable was declared and stores that
   distance in ``locals``. The interpreter uses the distance to find the
   right variable directly, which makes closures behave lexically.
   Variables not found in any local scope are treated as globals.

2. Static checks that do not need the program to run, such as
   ``return`` outside a function or ``this`` outside a class.
"""

from enum import Enum, auto

from . import nodes as n
from .errors import ZbSyntaxError


class _FunctionKind(Enum):
    NONE = auto()
    FUNCTION = auto()
    METHOD = auto()
    INITIALIZER = auto()


class _ClassKind(Enum):
    NONE = auto()
    CLASS = auto()
    SUBCLASS = auto()


class Resolver:
    def __init__(self):
        # Each scope maps a name to True once it is fully defined, or to
        # False while its initializer is still being resolved.
        self._scopes: list[dict[str, bool]] = []
        self._function = _FunctionKind.NONE
        self._class = _ClassKind.NONE
        self.locals: dict[n.Expr, int] = {}
        self.errors: list[ZbSyntaxError] = []

        self._stmt_handlers = {
            n.Block: self._block,
            n.Var: self._var,
            n.Function: self._function_decl,
            n.Class: self._class_decl,
            n.ExpressionStmt: self._expression_stmt,
            n.Print: self._expression_stmt,
            n.If: self._if,
            n.While: self._while,
            n.Return: self._return,
        }
        self._expr_handlers = {
            n.Literal: self._nothing,
            n.Grouping: self._grouping,
            n.Unary: self._unary,
            n.Binary: self._binary,
            n.Logical: self._binary,
            n.Variable: self._variable,
            n.Assign: self._assign,
            n.Call: self._call,
            n.Get: self._get,
            n.Set: self._set,
            n.ListLiteral: self._list,
            n.Index: self._index,
            n.IndexSet: self._index_set,
            n.This: self._this,
            n.Super: self._super,
        }

    def resolve(self, statements: list[n.Stmt]) -> list[ZbSyntaxError]:
        for stmt in statements:
            try:
                self._stmt(stmt)
            except RecursionError:
                self._error(stmt.line, "Code is nested too deeply.")
                break
        return self.errors

    # -- dispatch -------------------------------------------------------

    def _stmt(self, stmt: n.Stmt) -> None:
        self._stmt_handlers[type(stmt)](stmt)

    def _stmts(self, statements: list[n.Stmt]) -> None:
        for stmt in statements:
            self._stmt(stmt)

    def _expr(self, expr: n.Expr) -> None:
        self._expr_handlers[type(expr)](expr)

    # -- statements -----------------------------------------------------

    def _block(self, stmt: n.Block) -> None:
        self._begin_scope()
        self._stmts(stmt.statements)
        self._end_scope()

    def _var(self, stmt: n.Var) -> None:
        self._declare(stmt.name, stmt.line)
        if stmt.initializer is not None:
            self._expr(stmt.initializer)
        self._define(stmt.name)

    def _function_decl(self, stmt: n.Function) -> None:
        # Define the name first so the function can call itself.
        self._declare(stmt.name, stmt.line)
        self._define(stmt.name)
        self._resolve_function(stmt, _FunctionKind.FUNCTION)

    def _class_decl(self, stmt: n.Class) -> None:
        enclosing_class = self._class
        self._class = _ClassKind.CLASS
        self._declare(stmt.name, stmt.line)
        self._define(stmt.name)

        if stmt.superclass is not None:
            if stmt.superclass.name == stmt.name:
                self._error(
                    stmt.superclass.line,
                    "A class can't inherit from itself.",
                    f" at '{stmt.name}'",
                )
            self._class = _ClassKind.SUBCLASS
            self._expr(stmt.superclass)
            self._begin_scope()
            self._scopes[-1]["super"] = True

        self._begin_scope()
        self._scopes[-1]["this"] = True
        for method in stmt.methods:
            kind = (
                _FunctionKind.INITIALIZER
                if method.name == "init"
                else _FunctionKind.METHOD
            )
            self._resolve_function(method, kind)
        self._end_scope()

        if stmt.superclass is not None:
            self._end_scope()
        self._class = enclosing_class

    def _expression_stmt(self, stmt) -> None:
        self._expr(stmt.expression)

    def _if(self, stmt: n.If) -> None:
        self._expr(stmt.condition)
        self._stmt(stmt.then_branch)
        if stmt.else_branch is not None:
            self._stmt(stmt.else_branch)

    def _while(self, stmt: n.While) -> None:
        self._expr(stmt.condition)
        self._stmt(stmt.body)

    def _return(self, stmt: n.Return) -> None:
        if self._function is _FunctionKind.NONE:
            self._error(stmt.line, "Can't return from top-level code.", " at 'return'")
        if stmt.value is not None:
            if self._function is _FunctionKind.INITIALIZER:
                self._error(
                    stmt.line, "Can't return a value from an initializer.", " at 'return'"
                )
            self._expr(stmt.value)

    # -- expressions ----------------------------------------------------

    def _nothing(self, expr: n.Expr) -> None:
        pass

    def _grouping(self, expr: n.Grouping) -> None:
        self._expr(expr.expression)

    def _unary(self, expr: n.Unary) -> None:
        self._expr(expr.operand)

    def _binary(self, expr) -> None:
        self._expr(expr.left)
        self._expr(expr.right)

    def _variable(self, expr: n.Variable) -> None:
        if self._scopes and self._scopes[-1].get(expr.name) is False:
            self._error(
                expr.line,
                "Can't read local variable in its own initializer.",
                f" at '{expr.name}'",
            )
        self._resolve_local(expr, expr.name)

    def _assign(self, expr: n.Assign) -> None:
        self._expr(expr.value)
        self._resolve_local(expr, expr.name)

    def _call(self, expr: n.Call) -> None:
        self._expr(expr.callee)
        for arg in expr.args:
            self._expr(arg)

    def _get(self, expr: n.Get) -> None:
        self._expr(expr.obj)

    def _set(self, expr: n.Set) -> None:
        self._expr(expr.obj)
        self._expr(expr.value)

    def _list(self, expr: n.ListLiteral) -> None:
        for element in expr.elements:
            self._expr(element)

    def _index(self, expr: n.Index) -> None:
        self._expr(expr.obj)
        self._expr(expr.index)

    def _index_set(self, expr: n.IndexSet) -> None:
        self._expr(expr.obj)
        self._expr(expr.index)
        self._expr(expr.value)

    def _this(self, expr: n.This) -> None:
        if self._class is _ClassKind.NONE:
            self._error(expr.line, "Can't use 'this' outside of a class.", " at 'this'")
            return
        self._resolve_local(expr, "this")

    def _super(self, expr: n.Super) -> None:
        if self._class is _ClassKind.NONE:
            self._error(expr.line, "Can't use 'super' outside of a class.", " at 'super'")
            return
        if self._class is not _ClassKind.SUBCLASS:
            self._error(
                expr.line,
                "Can't use 'super' in a class with no superclass.",
                " at 'super'",
            )
            return
        self._resolve_local(expr, "super")

    # -- scopes ---------------------------------------------------------

    def _resolve_function(self, fn: n.Function, kind: _FunctionKind) -> None:
        enclosing = self._function
        self._function = kind
        self._begin_scope()
        for param in fn.params:
            self._declare(param, fn.line)
            self._define(param)
        self._stmts(fn.body)
        self._end_scope()
        self._function = enclosing

    def _resolve_local(self, expr: n.Expr, name: str) -> None:
        for depth, scope in enumerate(reversed(self._scopes)):
            if name in scope:
                self.locals[expr] = depth
                return
        # Not found locally: it is a global, looked up at runtime.

    def _begin_scope(self) -> None:
        self._scopes.append({})

    def _end_scope(self) -> None:
        self._scopes.pop()

    def _declare(self, name: str, line: int) -> None:
        if not self._scopes:
            return  # globals may be redeclared freely
        scope = self._scopes[-1]
        if name in scope:
            self._error(
                line, "Already a variable with this name in this scope.", f" at '{name}'"
            )
        scope[name] = False

    def _define(self, name: str) -> None:
        if self._scopes:
            self._scopes[-1][name] = True

    def _error(self, line: int, message: str, where: str = "") -> None:
        self.errors.append(ZbSyntaxError(line, message, where))
