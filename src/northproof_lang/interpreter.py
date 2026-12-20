# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Tree-walking interpreter with contract and safety checks.

Integers are signed 32-bit. Overflow, division by zero and out-of-bounds
indexing are hard errors, never silent wraparound.
"""
from __future__ import annotations

from . import ast_nodes as ast

INT_MIN = -(2 ** 31)
INT_MAX = 2 ** 31 - 1


class NorthProofError(Exception):
    """Base class for runtime safety/contract failures."""


class OverflowFault(NorthProofError):
    pass


class DivisionByZeroFault(NorthProofError):
    pass


class IndexFault(NorthProofError):
    pass


class ContractFault(NorthProofError):
    pass


class StepLimitFault(NorthProofError):
    pass


def check_int(value):
    if isinstance(value, bool) or not isinstance(value, int):
        return value
    if value < INT_MIN or value > INT_MAX:
        raise OverflowFault(f"integer overflow: {value} outside 32-bit range")
    return value


def trunc_div(a: int, b: int) -> int:
    if b == 0:
        raise DivisionByZeroFault("division by zero")
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return check_int(q)


class _Return(Exception):
    def __init__(self, value):
        self.value = value


class Interpreter:
    def __init__(self, program: ast.Program, check_contracts: bool = True,
                 max_steps: int = 100_000):
        self.functions = {f.name: f for f in program.functions}
        self.check_contracts = check_contracts
        self.max_steps = max_steps
        self.steps = 0
        self._depth = 0

    def call(self, name: str, args: list):
        if name not in self.functions:
            raise NorthProofError(f"unknown function {name!r}")
        fn = self.functions[name]
        if len(args) != len(fn.params):
            raise NorthProofError(
                f"{name} expects {len(fn.params)} args, got {len(args)}")
        if self._depth == 0:
            self.steps = 0
        self._depth += 1
        try:
            return self._call_inner(fn, name, args)
        finally:
            self._depth -= 1

    def _call_inner(self, fn, name: str, args: list):
        env = {p.name: a for p, a in zip(fn.params, args)}
        if self.check_contracts:
            for req in fn.requires:
                if not self.eval(req, dict(env)):
                    raise ContractFault(
                        f"precondition violated calling {name}")
        try:
            self.exec_block(fn.body, env)
            result = 0
        except _Return as ret:
            result = ret.value
        if self.check_contracts and fn.ensures:
            post_env = dict(env)
            post_env["result"] = result
            for ens in fn.ensures:
                if not self.eval(ens, post_env):
                    raise ContractFault(
                        f"postcondition violated in {name}: result={result!r}")
        return result

    def exec_block(self, stmts: list, env: dict) -> None:
        for stmt in stmts:
            self.exec_stmt(stmt, env)

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.max_steps:
            raise StepLimitFault("step limit exceeded (possible infinite loop)")

    def exec_stmt(self, stmt, env: dict) -> None:
        self._tick()
        if isinstance(stmt, ast.Let):
            env[stmt.name] = self.eval(stmt.value, env)
        elif isinstance(stmt, ast.Assign):
            env[stmt.name] = self.eval(stmt.value, env)
        elif isinstance(stmt, ast.Return):
            value = self.eval(stmt.value, env) if stmt.value is not None else 0
            raise _Return(value)
        elif isinstance(stmt, ast.If):
            branch = stmt.then_body if self.eval(stmt.condition, env) \
                else stmt.else_body
            self.exec_block(branch, env)
        elif isinstance(stmt, ast.While):
            prev_variant = None
            while True:
                self._tick()
                if self.check_contracts:
                    for inv in stmt.invariants:
                        if not self.eval(inv, dict(env)):
                            raise ContractFault("loop invariant violated")
                if not self.eval(stmt.condition, env):
                    break
                if stmt.decreases is not None:
                    variant = self.eval(stmt.decreases, dict(env))
                    if prev_variant is not None and not variant < prev_variant:
                        raise ContractFault("loop variant did not decrease")
                    prev_variant = variant
                self.exec_block(stmt.body, env)
        elif isinstance(stmt, ast.ExprStmt):
            self.eval(stmt.value, env)
        else:  # pragma: no cover
            raise NorthProofError(f"unknown statement {stmt!r}")

    def eval(self, node, env: dict):
        if isinstance(node, ast.IntLit):
            return check_int(node.value)
        if isinstance(node, ast.BoolLit):
            return node.value
        if isinstance(node, ast.Var):
            if node.name not in env:
                raise NorthProofError(f"undefined variable {node.name!r}")
            return env[node.name]
        if isinstance(node, ast.ArrayLit):
            return [self.eval(e, env) for e in node.elements]
        if isinstance(node, ast.Unary):
            val = self.eval(node.operand, env)
            if node.op == "-":
                return check_int(-val)
            if node.op == "not":
                return not val
        if isinstance(node, ast.Index):
            arr = self.eval(node.array, env)
            idx = self.eval(node.index, env)
            if not isinstance(arr, list):
                raise NorthProofError("indexing a non-array value")
            if idx < 0 or idx >= len(arr):
                raise IndexFault(
                    f"index {idx} out of bounds for length {len(arr)}")
            return arr[idx]
        if isinstance(node, ast.Call):
            if node.name == "len":
                if len(node.args) != 1:
                    raise NorthProofError("len() takes one argument")
                return len(self.eval(node.args[0], env))
            if node.name == "abs":
                return check_int(abs(self.eval(node.args[0], env)))
            if node.name in ("min", "max"):
                vals = [self.eval(a, env) for a in node.args]
                return min(vals) if node.name == "min" else max(vals)
            args = [self.eval(a, env) for a in node.args]
            return self.call(node.name, args)
        if isinstance(node, ast.Binary):
            if node.op == "and":
                return bool(self.eval(node.left, env)) and \
                    bool(self.eval(node.right, env))
            if node.op == "or":
                return bool(self.eval(node.left, env)) or \
                    bool(self.eval(node.right, env))
            left = self.eval(node.left, env)
            right = self.eval(node.right, env)
            op = node.op
            if op == "+":
                return check_int(left + right)
            if op == "-":
                return check_int(left - right)
            if op == "*":
                return check_int(left * right)
            if op == "/":
                return trunc_div(left, right)
            if op == "%":
                if right == 0:
                    raise DivisionByZeroFault("modulo by zero")
                return check_int(left - trunc_div(left, right) * right)
            if op == "==":
                return left == right
            if op == "!=":
                return left != right
            if op == "<":
                return left < right
            if op == "<=":
                return left <= right
            if op == ">":
                return left > right
            if op == ">=":
                return left >= right
        raise NorthProofError(f"cannot evaluate {node!r}")
