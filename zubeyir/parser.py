"""Recursive descent parser: tokens -> list of statements (the AST).

Grammar, from lowest to highest precedence:

    program     -> declaration* EOF
    declaration -> classDecl | funDecl | varDecl | statement
    classDecl   -> "class" IDENT ( "<" IDENT )? "{" function* "}"
    funDecl     -> "fun" function
    function    -> IDENT "(" ( IDENT ( "," IDENT )* )? ")" block
    varDecl     -> "var" IDENT ( "=" expression )? ";"
    statement   -> exprStmt | forStmt | ifStmt | printStmt
                 | returnStmt | whileStmt | block
    expression  -> assignment
    assignment  -> ( call "." IDENT | call "[" expression "]" | IDENT )
                   "=" assignment
                 | or
    or          -> and ( "or" and )*
    and         -> equality ( "and" equality )*
    equality    -> comparison ( ( "!=" | "==" ) comparison )*
    comparison  -> term ( ( ">" | ">=" | "<" | "<=" ) term )*
    term        -> factor ( ( "-" | "+" ) factor )*
    factor      -> unary ( ( "/" | "*" ) unary )*
    unary       -> ( "!" | "-" ) unary | call
    call        -> primary ( "(" args? ")" | "." IDENT | "[" expression "]" )*
    primary     -> NUMBER | STRING | "true" | "false" | "nil" | "this"
                 | IDENT | "(" expression ")" | "super" "." IDENT
                 | "[" ( expression ( "," expression )* )? "]"

On a syntax error the parser records it, skips ahead to the next likely
statement boundary and continues, so several errors can be reported at once.
"""

from . import nodes as n
from .errors import ZbSyntaxError
from .tokens import Token, TokenType as T


class _ParseError(Exception):
    """Internal signal used to unwind to the nearest statement boundary."""


# Tokens that usually start a new statement; used for error recovery.
_STATEMENT_STARTS = {T.CLASS, T.FUN, T.VAR, T.FOR, T.IF, T.WHILE, T.PRINT, T.RETURN}

_EQUALITY = {T.BANG_EQUAL, T.EQUAL_EQUAL}
_COMPARISON = {T.GREATER, T.GREATER_EQUAL, T.LESS, T.LESS_EQUAL}
_TERM = {T.MINUS, T.PLUS}
_FACTOR = {T.SLASH, T.STAR}
_PRIMARY_STARTS = {
    T.FALSE, T.TRUE, T.NIL, T.NUMBER, T.STRING, T.IDENTIFIER,
    T.THIS, T.SUPER, T.LEFT_PAREN, T.LEFT_BRACKET,
}


class Parser:
    def __init__(self, tokens: list[Token]):
        self._tokens = tokens
        self._current = 0
        self.errors: list[ZbSyntaxError] = []

    def parse(self) -> list[n.Stmt]:
        statements: list[n.Stmt] = []
        try:
            while not self._at_end():
                stmt = self._declaration()
                if stmt is not None:
                    statements.append(stmt)
        except RecursionError:
            # Pathologically deep nesting; report it instead of crashing.
            self._report(self._peek(), "Code is nested too deeply.")
        return statements

    # -- declarations ---------------------------------------------------

    def _declaration(self) -> n.Stmt | None:
        try:
            if self._match(T.CLASS):
                return self._class_declaration()
            if self._match(T.FUN):
                return self._function("function")
            if self._match(T.VAR):
                return self._var_declaration()
            return self._statement()
        except _ParseError:
            self._synchronize()
            return None

    def _class_declaration(self) -> n.Class:
        name = self._consume(T.IDENTIFIER, "Expect class name.")
        superclass = None
        if self._match(T.LESS):
            parent = self._consume(T.IDENTIFIER, "Expect superclass name.")
            superclass = n.Variable(parent.lexeme, line=parent.line)
        self._consume(T.LEFT_BRACE, "Expect '{' before class body.")
        methods = []
        while not self._check(T.RIGHT_BRACE) and not self._at_end():
            methods.append(self._function("method"))
        self._consume(T.RIGHT_BRACE, "Expect '}' after class body.")
        return n.Class(name.lexeme, superclass, methods, line=name.line)

    def _function(self, kind: str) -> n.Function:
        name = self._consume(T.IDENTIFIER, f"Expect {kind} name.")
        self._consume(T.LEFT_PAREN, f"Expect '(' after {kind} name.")
        params: list[str] = []
        if not self._check(T.RIGHT_PAREN):
            params.append(self._consume(T.IDENTIFIER, "Expect parameter name.").lexeme)
            while self._match(T.COMMA):
                params.append(
                    self._consume(T.IDENTIFIER, "Expect parameter name.").lexeme
                )
        self._consume(T.RIGHT_PAREN, "Expect ')' after parameters.")
        self._consume(T.LEFT_BRACE, f"Expect '{{' before {kind} body.")
        body = self._block_body()
        return n.Function(name.lexeme, params, body, line=name.line)

    def _var_declaration(self) -> n.Var:
        name = self._consume(T.IDENTIFIER, "Expect variable name.")
        initializer = self._expression() if self._match(T.EQUAL) else None
        self._consume(T.SEMICOLON, "Expect ';' after variable declaration.")
        return n.Var(name.lexeme, initializer, line=name.line)

    # -- statements -----------------------------------------------------

    def _statement(self) -> n.Stmt:
        if self._match(T.PRINT):
            line = self._previous().line
            value = self._expression()
            self._consume(T.SEMICOLON, "Expect ';' after value.")
            return n.Print(value, line=line)
        if self._match(T.LEFT_BRACE):
            line = self._previous().line
            return n.Block(self._block_body(), line=line)
        if self._match(T.IF):
            return self._if_statement()
        if self._match(T.WHILE):
            return self._while_statement()
        if self._match(T.FOR):
            return self._for_statement()
        if self._match(T.RETURN):
            return self._return_statement()
        return self._expression_statement()

    def _block_body(self) -> list[n.Stmt]:
        """Parse declarations up to the closing '}' (the '{' is consumed)."""
        statements = []
        while not self._check(T.RIGHT_BRACE) and not self._at_end():
            stmt = self._declaration()
            if stmt is not None:
                statements.append(stmt)
        self._consume(T.RIGHT_BRACE, "Expect '}' after block.")
        return statements

    def _if_statement(self) -> n.If:
        line = self._previous().line
        self._consume(T.LEFT_PAREN, "Expect '(' after 'if'.")
        condition = self._expression()
        self._consume(T.RIGHT_PAREN, "Expect ')' after if condition.")
        then_branch = self._statement()
        else_branch = self._statement() if self._match(T.ELSE) else None
        return n.If(condition, then_branch, else_branch, line=line)

    def _while_statement(self) -> n.While:
        line = self._previous().line
        self._consume(T.LEFT_PAREN, "Expect '(' after 'while'.")
        condition = self._expression()
        self._consume(T.RIGHT_PAREN, "Expect ')' after while condition.")
        return n.While(condition, self._statement(), line=line)

    def _for_statement(self) -> n.Stmt:
        """Parse a C-style for loop and rewrite it as a while loop.

        for (init; cond; step) body   becomes   { init; while (cond) { body step; } }
        """
        line = self._previous().line
        self._consume(T.LEFT_PAREN, "Expect '(' after 'for'.")
        if self._match(T.SEMICOLON):
            initializer = None
        elif self._match(T.VAR):
            initializer = self._var_declaration()
        else:
            initializer = self._expression_statement()

        condition = None if self._check(T.SEMICOLON) else self._expression()
        self._consume(T.SEMICOLON, "Expect ';' after loop condition.")
        increment = None if self._check(T.RIGHT_PAREN) else self._expression()
        self._consume(T.RIGHT_PAREN, "Expect ')' after for clauses.")
        body = self._statement()

        if increment is not None:
            step = n.ExpressionStmt(increment, line=increment.line)
            body = n.Block([body, step], line=body.line)
        if condition is None:
            condition = n.Literal(True, line=line)
        loop: n.Stmt = n.While(condition, body, line=line)
        if initializer is not None:
            loop = n.Block([initializer, loop], line=line)
        return loop

    def _return_statement(self) -> n.Return:
        line = self._previous().line
        value = None if self._check(T.SEMICOLON) else self._expression()
        self._consume(T.SEMICOLON, "Expect ';' after return value.")
        return n.Return(value, line=line)

    def _expression_statement(self) -> n.ExpressionStmt:
        expr = self._expression()
        self._consume(T.SEMICOLON, "Expect ';' after expression.")
        return n.ExpressionStmt(expr, line=expr.line)

    # -- expressions ----------------------------------------------------

    def _expression(self) -> n.Expr:
        return self._assignment()

    def _assignment(self) -> n.Expr:
        target = self._or()
        if self._match(T.EQUAL):
            equals = self._previous()
            value = self._assignment()  # right-associative
            if isinstance(target, n.Variable):
                return n.Assign(target.name, value, line=target.line)
            if isinstance(target, n.Get):
                return n.Set(target.obj, target.name, value, line=target.line)
            if isinstance(target, n.Index):
                return n.IndexSet(target.obj, target.index, value, line=target.line)
            # Report, but keep parsing: the parser is not confused here.
            self._report(equals, "Invalid assignment target.")
        return target

    def _or(self) -> n.Expr:
        expr = self._and()
        while self._match(T.OR):
            op = self._previous()
            expr = n.Logical(expr, "or", self._and(), line=op.line)
        return expr

    def _and(self) -> n.Expr:
        expr = self._equality()
        while self._match(T.AND):
            op = self._previous()
            expr = n.Logical(expr, "and", self._equality(), line=op.line)
        return expr

    def _binary(self, operand, operators: set[T]) -> n.Expr:
        """Parse a left-associative chain of binary operators."""
        expr = operand()
        while self._peek().type in operators:
            op = self._advance()
            expr = n.Binary(expr, op.lexeme, operand(), line=op.line)
        return expr

    def _equality(self) -> n.Expr:
        return self._binary(self._comparison, _EQUALITY)

    def _comparison(self) -> n.Expr:
        return self._binary(self._term, _COMPARISON)

    def _term(self) -> n.Expr:
        return self._binary(self._factor, _TERM)

    def _factor(self) -> n.Expr:
        return self._binary(self._unary, _FACTOR)

    def _unary(self) -> n.Expr:
        if self._match(T.BANG, T.MINUS):
            op = self._previous()
            return n.Unary(op.lexeme, self._unary(), line=op.line)
        return self._call()

    def _call(self) -> n.Expr:
        expr = self._primary()
        while True:
            if self._match(T.LEFT_PAREN):
                paren = self._previous()
                args = []
                if not self._check(T.RIGHT_PAREN):
                    args.append(self._expression())
                    while self._match(T.COMMA):
                        args.append(self._expression())
                self._consume(T.RIGHT_PAREN, "Expect ')' after arguments.")
                expr = n.Call(expr, args, line=paren.line)
            elif self._match(T.DOT):
                name = self._consume(T.IDENTIFIER, "Expect property name after '.'.")
                expr = n.Get(expr, name.lexeme, line=name.line)
            elif self._match(T.LEFT_BRACKET):
                bracket = self._previous()
                index = self._expression()
                self._consume(T.RIGHT_BRACKET, "Expect ']' after index.")
                expr = n.Index(expr, index, line=bracket.line)
            else:
                return expr

    def _primary(self) -> n.Expr:
        token = self._peek()
        kind = token.type
        if kind not in _PRIMARY_STARTS:
            raise self._error(token, "Expect expression.")
        self._advance()
        line = token.line
        if kind is T.FALSE:
            return n.Literal(False, line=line)
        if kind is T.TRUE:
            return n.Literal(True, line=line)
        if kind is T.NIL:
            return n.Literal(None, line=line)
        if kind is T.NUMBER or kind is T.STRING:
            return n.Literal(token.literal, line=line)
        if kind is T.IDENTIFIER:
            return n.Variable(token.lexeme, line=line)
        if kind is T.THIS:
            return n.This(line=line)
        if kind is T.SUPER:
            self._consume(T.DOT, "Expect '.' after 'super'.")
            method = self._consume(T.IDENTIFIER, "Expect superclass method name.")
            return n.Super(method.lexeme, line=line)
        if kind is T.LEFT_PAREN:
            expr = self._expression()
            self._consume(T.RIGHT_PAREN, "Expect ')' after expression.")
            return n.Grouping(expr, line=line)
        if kind is T.LEFT_BRACKET:
            elements = []
            if not self._check(T.RIGHT_BRACKET):
                elements.append(self._expression())
                while self._match(T.COMMA):
                    elements.append(self._expression())
            self._consume(T.RIGHT_BRACKET, "Expect ']' after list elements.")
            return n.ListLiteral(elements, line=line)
        raise AssertionError(f"unhandled primary token {kind}")  # pragma: no cover

    # -- token helpers --------------------------------------------------

    def _peek(self) -> Token:
        return self._tokens[self._current]

    def _previous(self) -> Token:
        return self._tokens[self._current - 1]

    def _at_end(self) -> bool:
        return self._peek().type is T.EOF

    def _advance(self) -> Token:
        token = self._tokens[self._current]
        if token.type is not T.EOF:
            self._current += 1
        return token

    def _check(self, kind: T) -> bool:
        return self._peek().type is kind

    def _match(self, *kinds: T) -> bool:
        if self._peek().type in kinds:
            self._advance()
            return True
        return False

    def _consume(self, kind: T, message: str) -> Token:
        if self._check(kind):
            return self._advance()
        raise self._error(self._peek(), message)

    # -- errors ---------------------------------------------------------

    def _report(self, token: Token, message: str) -> None:
        self.errors.append(ZbSyntaxError(self._line_of(token), message, _where(token)))

    def _line_of(self, token: Token) -> int:
        # Something missing at the end belongs to the last line with code,
        # not to the empty line after the final newline.
        if token.type is T.EOF and self._current > 0:
            return self._tokens[self._current - 1].line
        return token.line

    def _error(self, token: Token, message: str) -> _ParseError:
        self._report(token, message)
        return _ParseError()

    def _synchronize(self) -> None:
        """Skip tokens until the start of what looks like the next statement."""
        self._advance()
        while not self._at_end():
            if self._previous().type is T.SEMICOLON:
                return
            if self._peek().type in _STATEMENT_STARTS:
                return
            self._advance()


def _where(token: Token) -> str:
    return " at end" if token.type is T.EOF else f" at '{token.lexeme}'"
