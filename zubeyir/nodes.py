"""AST node definitions.

Nodes are plain dataclasses that hold data only; the resolver and the
interpreter decide what to do with them. Every node records the source
``line`` it came from so that any later error can point back to it.

Nodes compare and hash by identity (``eq=False``) because the resolver
uses expression nodes as dictionary keys.
"""

from dataclasses import dataclass, field, fields
from typing import Any

_node = dataclass(eq=False, slots=True)


@_node
class Node:
    line: int = field(kw_only=True)


@_node
class Expr(Node):
    pass


@_node
class Stmt(Node):
    pass


# -- expressions ---------------------------------------------------------


@_node
class Literal(Expr):
    value: Any


@_node
class Grouping(Expr):
    expression: Expr


@_node
class Unary(Expr):
    op: str
    operand: Expr


@_node
class Binary(Expr):
    left: Expr
    op: str
    right: Expr


@_node
class Logical(Expr):
    left: Expr
    op: str  # "and" or "or"
    right: Expr


@_node
class Variable(Expr):
    name: str


@_node
class Assign(Expr):
    name: str
    value: Expr


@_node
class Call(Expr):
    callee: Expr
    args: list[Expr]


@_node
class Get(Expr):
    obj: Expr
    name: str


@_node
class Set(Expr):
    obj: Expr
    name: str
    value: Expr


@_node
class ListLiteral(Expr):
    elements: list[Expr]


@_node
class Index(Expr):
    obj: Expr
    index: Expr


@_node
class IndexSet(Expr):
    obj: Expr
    index: Expr
    value: Expr


@_node
class This(Expr):
    pass


@_node
class Super(Expr):
    method: str


# -- statements ----------------------------------------------------------


@_node
class ExpressionStmt(Stmt):
    expression: Expr


@_node
class Print(Stmt):
    expression: Expr


@_node
class Var(Stmt):
    name: str
    initializer: Expr | None


@_node
class Block(Stmt):
    statements: list[Stmt]


@_node
class If(Stmt):
    condition: Expr
    then_branch: Stmt
    else_branch: Stmt | None


@_node
class While(Stmt):
    condition: Expr
    body: Stmt


@_node
class Function(Stmt):
    name: str
    params: list[str]
    body: list[Stmt]


@_node
class Return(Stmt):
    value: Expr | None


@_node
class Class(Stmt):
    name: str
    superclass: Variable | None
    methods: list[Function]


def dump(node: Any) -> str:
    """Render a node tree as a compact s-expression (handy in tests)."""
    if isinstance(node, Node):
        parts = [type(node).__name__]
        parts += [dump(getattr(node, f.name)) for f in fields(node) if f.name != "line"]
        return "(" + " ".join(parts) + ")"
    if isinstance(node, list):
        return "[" + " ".join(dump(item) for item in node) + "]"
    if isinstance(node, float) and node.is_integer():
        return str(int(node))
    return repr(node)
