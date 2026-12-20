# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Recursive-descent parser for NorthProof."""
from __future__ import annotations

from . import ast_nodes as ast
from .lexer import Token, tokenize


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    @property
    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self) -> str:
        return self.cur.value

    def advance(self) -> Token:
        tok = self.cur
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def expect(self, value: str) -> Token:
        if self.cur.value != value:
            raise ParseError(
                f"expected {value!r}, got {self.cur.value!r} "
                f"at {self.cur.line}:{self.cur.col}")
        return self.advance()

    def accept(self, value: str) -> bool:
        if self.cur.value == value:
            self.advance()
            return True
        return False

    def expect_ident(self) -> str:
        if self.cur.kind != "IDENT":
            raise ParseError(
                f"expected identifier, got {self.cur.value!r} "
                f"at {self.cur.line}:{self.cur.col}")
        return self.advance().value

    # -- program ---------------------------------------------------------
    def parse_program(self) -> ast.Program:
        functions = []
        while self.cur.kind != "EOF":
            functions.append(self.parse_function())
        if not functions:
            raise ParseError("empty program: expected at least one fn")
        return ast.Program(functions)

    def parse_type(self) -> str:
        if self.cur.value == "array":
            self.advance()
            if self.accept("["):
                inner = self.parse_type()
                self.expect("]")
                return f"array[{inner}]"
            return "array"
        if self.cur.kind == "IDENT":
            return self.advance().value
        raise ParseError(f"expected type at {self.cur.line}:{self.cur.col}")

    def parse_function(self) -> ast.Function:
        self.expect("fn")
        name = self.expect_ident()
        self.expect("(")
        params: list[ast.Param] = []
        if self.peek() != ")":
            while True:
                pname = self.expect_ident()
                ptype = "int"
                if self.accept(":"):
                    ptype = self.parse_type()
                params.append(ast.Param(pname, ptype))
                if not self.accept(","):
                    break
        self.expect(")")
        return_type = "int"
        if self.accept("->"):
            return_type = self.parse_type()
        requires, ensures = [], []
        while self.peek() in ("requires", "ensures"):
            kind = self.advance().value
            expr = self.parse_expr()
            self.accept(";")
            (requires if kind == "requires" else ensures).append(expr)
        body = self.parse_block()
        return ast.Function(name, params, return_type, requires, ensures, body)

    def parse_block(self) -> list:
        self.expect("{")
        stmts = []
        while self.peek() != "}":
            if self.cur.kind == "EOF":
                raise ParseError("unterminated block")
            stmts.append(self.parse_stmt())
        self.expect("}")
        return stmts

    def parse_stmt(self):
        tok = self.peek()
        if tok == "let":
            self.advance()
            name = self.expect_ident()
            type_name = None
            if self.accept(":"):
                type_name = self.parse_type()
            self.expect("=")
            value = self.parse_expr()
            self.accept(";")
            return ast.Let(name, value, type_name)
        if tok == "return":
            self.advance()
            if self.peek() in (";", "}"):
                self.accept(";")
                return ast.Return(None)
            value = self.parse_expr()
            self.accept(";")
            return ast.Return(value)
        if tok == "if":
            self.advance()
            cond = self.parse_expr()
            then_body = self.parse_block()
            else_body: list = []
            if self.accept("else"):
                if self.peek() == "if":
                    else_body = [self.parse_stmt()]
                else:
                    else_body = self.parse_block()
            return ast.If(cond, then_body, else_body)
        if tok == "while":
            self.advance()
            cond = self.parse_expr()
            invariants = []
            decreases = None
            while self.peek() in ("invariant", "decreases"):
                kind = self.advance().value
                expr = self.parse_expr()
                self.accept(";")
                if kind == "invariant":
                    invariants.append(expr)
                else:
                    decreases = expr
            body = self.parse_block()
            return ast.While(cond, body, invariants, decreases)
        # assignment or expression statement
        if self.cur.kind == "IDENT" and self.tokens[self.pos + 1].value == "=":
            name = self.advance().value
            self.expect("=")
            value = self.parse_expr()
            self.accept(";")
            return ast.Assign(name, value)
        value = self.parse_expr()
        self.accept(";")
        return ast.ExprStmt(value)

    # -- expressions -----------------------------------------------------
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        node = self.parse_and()
        while self.peek() == "or":
            self.advance()
            node = ast.Binary("or", node, self.parse_and())
        return node

    def parse_and(self):
        node = self.parse_equality()
        while self.peek() == "and":
            self.advance()
            node = ast.Binary("and", node, self.parse_equality())
        return node

    def parse_equality(self):
        node = self.parse_comparison()
        while self.peek() in ("==", "!="):
            op = self.advance().value
            node = ast.Binary(op, node, self.parse_comparison())
        return node

    def parse_comparison(self):
        node = self.parse_additive()
        while self.peek() in ("<", "<=", ">", ">="):
            op = self.advance().value
            node = ast.Binary(op, node, self.parse_additive())
        return node

    def parse_additive(self):
        node = self.parse_multiplicative()
        while self.peek() in ("+", "-"):
            op = self.advance().value
            node = ast.Binary(op, node, self.parse_multiplicative())
        return node

    def parse_multiplicative(self):
        node = self.parse_unary()
        while self.peek() in ("*", "/", "%"):
            op = self.advance().value
            node = ast.Binary(op, node, self.parse_unary())
        return node

    def parse_unary(self):
        if self.peek() in ("-", "not"):
            op = self.advance().value
            return ast.Unary(op, self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self):
        node = self.parse_primary()
        while self.peek() == "[":
            self.advance()
            index = self.parse_expr()
            self.expect("]")
            node = ast.Index(node, index)
        return node

    def parse_primary(self):
        tok = self.cur
        if tok.kind == "INT":
            self.advance()
            return ast.IntLit(int(tok.value))
        if tok.value == "true":
            self.advance()
            return ast.BoolLit(True)
        if tok.value == "false":
            self.advance()
            return ast.BoolLit(False)
        if tok.value == "(":
            self.advance()
            node = self.parse_expr()
            self.expect(")")
            return node
        if tok.value == "[":
            self.advance()
            elements = []
            if self.peek() != "]":
                while True:
                    elements.append(self.parse_expr())
                    if not self.accept(","):
                        break
            self.expect("]")
            return ast.ArrayLit(elements)
        if tok.kind == "IDENT":
            name = self.advance().value
            if self.accept("("):
                args = []
                if self.peek() != ")":
                    while True:
                        args.append(self.parse_expr())
                        if not self.accept(","):
                            break
                self.expect(")")
                return ast.Call(name, args)
            return ast.Var(name)
        raise ParseError(
            f"unexpected token {tok.value!r} at {tok.line}:{tok.col}")


def parse(source: str) -> ast.Program:
    return Parser(tokenize(source)).parse_program()


def parse_expression(source: str):
    parser = Parser(tokenize(source))
    node = parser.parse_expr()
    if parser.cur.kind != "EOF":
        raise ParseError(f"trailing tokens after expression: {parser.peek()!r}")
    return node
