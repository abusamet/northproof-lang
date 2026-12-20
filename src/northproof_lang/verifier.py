# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Static verifier: interval analysis + symbolic path exploration +
bounded exhaustive checking with counterexample generation.

Honesty note: this is bounded verification for a research prototype.
``proved_bounded`` means "no violation exists inside the stated finite
domain", not a machine-checked proof for all inputs or down to machine
code. ``proved_interval`` means interval analysis discharged every
safety obligation it could see; postconditions still rely on the
bounded check unless they are trivially discharged.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from . import ast_nodes as ast
from .interpreter import INT_MAX, INT_MIN, Interpreter, NorthProofError

INF = 10 ** 18


@dataclass
class Interval:
    lo: int = -INF
    hi: int = INF

    def hull(self, other: "Interval") -> "Interval":
        return Interval(min(self.lo, other.lo), max(self.hi, other.hi))

    def contains_zero(self) -> bool:
        return self.lo <= 0 <= self.hi

    def within_int32(self) -> bool:
        return self.lo >= INT_MIN and self.hi <= INT_MAX


@dataclass
class Obligation:
    kind: str          # div-zero | index | overflow
    detail: str
    discharged: bool


@dataclass
class VerifyResult:
    function: str
    status: str        # proved_interval | proved_bounded | counterexample | unknown
    method: str
    domain: dict = field(default_factory=dict)
    inputs_tested: int = 0
    paths_explored: int = 0
    obligations: list = field(default_factory=list)
    counterexample: dict | None = None
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "function": self.function,
            "status": self.status,
            "method": self.method,
            "domain": self.domain,
            "inputs_tested": self.inputs_tested,
            "paths_explored": self.paths_explored,
            "obligations": [
                {"kind": o.kind, "detail": o.detail, "discharged": o.discharged}
                for o in self.obligations],
            "counterexample": self.counterexample,
            "notes": self.notes,
        }


# ----------------------------------------------------------------------
# Interval analysis
# ----------------------------------------------------------------------
def _const(node):
    if isinstance(node, ast.IntLit):
        return node.value
    if isinstance(node, ast.Unary) and node.op == "-":
        inner = _const(node.operand)
        return -inner if inner is not None else None
    return None


def _seed_intervals(fn: ast.Function) -> dict[str, Interval]:
    env: dict[str, Interval] = {}
    for p in fn.params:
        if p.type_name == "bool":
            env[p.name] = Interval(0, 1)
        elif p.type_name.startswith("array"):
            env[p.name] = Interval(0, INF)  # length interval
        else:
            env[p.name] = Interval(INT_MIN, INT_MAX)
    for req in fn.requires:
        _apply_constraint(req, env)
    return env


def _apply_constraint(node, env: dict[str, Interval]) -> None:
    """Tighten intervals from simple `x <op> const` requires clauses."""
    if isinstance(node, ast.Binary) and node.op == "and":
        _apply_constraint(node.left, env)
        _apply_constraint(node.right, env)
        return
    if not isinstance(node, ast.Binary):
        return
    # len(arr) <op> const
    if isinstance(node.left, ast.Call) and node.left.name == "len" \
            and isinstance(node.left.args[0], ast.Var):
        name, const, op = node.left.args[0].name, _const(node.right), node.op
    elif isinstance(node.left, ast.Var):
        name, const, op = node.left.name, _const(node.right), node.op
    elif isinstance(node.right, ast.Var):
        name, const = node.right.name, _const(node.left)
        op = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}.get(node.op, node.op)
    else:
        return
    if const is None or name not in env:
        return
    iv = env[name]
    if op == ">=":
        iv.lo = max(iv.lo, const)
    elif op == ">":
        iv.lo = max(iv.lo, const + 1)
    elif op == "<=":
        iv.hi = min(iv.hi, const)
    elif op == "<":
        iv.hi = min(iv.hi, const - 1)
    elif op == "==":
        iv.lo = iv.hi = const
    elif op == "!=" and const == 0:
        # cannot represent a hole; record via lo bound only if one-sided
        if iv.lo == 0:
            iv.lo = 1
        elif iv.hi == 0:
            iv.hi = -1


class IntervalAnalyzer:
    def __init__(self, fn: ast.Function):
        self.fn = fn
        self.obligations: list[Obligation] = []

    def analyze(self) -> list[Obligation]:
        env = _seed_intervals(self.fn)
        self._block(self.fn.body, env)
        # one entry per kind: an open obligation always wins over a
        # discharged one, so widening passes cannot hide a failure
        by_kind: dict[str, Obligation] = {}
        for ob in self.obligations:
            existing = by_kind.get(ob.kind)
            if existing is None or (existing.discharged and not ob.discharged):
                by_kind[ob.kind] = ob
        return list(by_kind.values())

    def _block(self, stmts, env):
        for stmt in stmts:
            self._stmt(stmt, env)
        return env

    def _stmt(self, stmt, env):
        if isinstance(stmt, (ast.Let, ast.Assign)):
            env[stmt.name] = self._expr(stmt.value, env)
        elif isinstance(stmt, ast.Return):
            if stmt.value is not None:
                self._expr(stmt.value, env)
        elif isinstance(stmt, ast.ExprStmt):
            self._expr(stmt.value, env)
        elif isinstance(stmt, ast.If):
            self._expr(stmt.condition, env)
            then_env = self._block(stmt.then_body, dict(env))
            else_env = self._block(stmt.else_body, dict(env))
            for key in set(then_env) | set(else_env):
                a = then_env.get(key, Interval())
                b = else_env.get(key, Interval())
                env[key] = a.hull(b)
        elif isinstance(stmt, ast.While):
            # widening: iterate the body a few times, hulling each pass
            for _ in range(3):
                self._expr(stmt.condition, env)
                body_env = self._block(stmt.body, dict(env))
                changed = False
                for key, iv in body_env.items():
                    merged = env.get(key, Interval()).hull(iv)
                    if key not in env or (merged.lo, merged.hi) != \
                            (env[key].lo, env[key].hi):
                        env[key] = merged
                        changed = True
                if not changed:
                    break

    def _expr(self, node, env) -> Interval:
        if isinstance(node, ast.IntLit):
            return Interval(node.value, node.value)
        if isinstance(node, ast.BoolLit):
            return Interval(int(node.value), int(node.value))
        if isinstance(node, ast.Var):
            return env.get(node.name, Interval())
        if isinstance(node, ast.ArrayLit):
            for e in node.elements:
                self._expr(e, env)
            return Interval(len(node.elements), len(node.elements))
        if isinstance(node, ast.Unary):
            iv = self._expr(node.operand, env)
            if node.op == "-":
                result = Interval(-iv.hi, -iv.lo)
                self._overflow(result, "negation")
                return result
            return Interval(0, 1)
        if isinstance(node, ast.Index):
            arr_iv = self._expr(node.array, env)
            idx_iv = self._expr(node.index, env)
            ok = idx_iv.lo >= 0 and idx_iv.hi < arr_iv.lo
            self.obligations.append(Obligation(
                "index",
                f"index in [{idx_iv.lo},{idx_iv.hi}], "
                f"length >= {arr_iv.lo}",
                ok))
            return Interval(INT_MIN, INT_MAX)
        if isinstance(node, ast.Call):
            if node.name == "len" and isinstance(node.args[0], ast.Var):
                return env.get(node.args[0].name, Interval(0, INF))
            for a in node.args:
                self._expr(a, env)
            return Interval(INT_MIN, INT_MAX)
        if isinstance(node, ast.Binary):
            left = self._expr(node.left, env)
            right = self._expr(node.right, env)
            op = node.op
            if op == "+":
                result = Interval(left.lo + right.lo, left.hi + right.hi)
                self._overflow(result, "addition")
                return result
            if op == "-":
                result = Interval(left.lo - right.hi, left.hi - right.lo)
                self._overflow(result, "subtraction")
                return result
            if op == "*":
                corners = [left.lo * right.lo, left.lo * right.hi,
                           left.hi * right.lo, left.hi * right.hi]
                result = Interval(min(corners), max(corners))
                self._overflow(result, "multiplication")
                return result
            if op in ("/", "%"):
                ok = not right.contains_zero()
                self.obligations.append(Obligation(
                    "div-zero",
                    f"divisor interval [{right.lo},{right.hi}] excludes 0",
                    ok))
                return Interval(INT_MIN, INT_MAX)
            return Interval(0, 1)
        return Interval()

    def _overflow(self, iv: Interval, what: str) -> None:
        self.obligations.append(Obligation(
            "overflow",
            f"{what} result in [{iv.lo},{iv.hi}] within int32",
            iv.within_int32()))


# ----------------------------------------------------------------------
# Symbolic path exploration (branch structure + path conditions)
# ----------------------------------------------------------------------
def symbolic_paths(fn: ast.Function, limit: int = 256) -> list[list[str]]:
    paths: list[list[str]] = []

    def describe(node) -> str:
        if isinstance(node, ast.Binary):
            return f"{describe(node.left)} {node.op} {describe(node.right)}"
        if isinstance(node, ast.Var):
            return node.name
        if isinstance(node, ast.IntLit):
            return str(node.value)
        if isinstance(node, ast.Call):
            return f"{node.name}({', '.join(describe(a) for a in node.args)})"
        if isinstance(node, ast.Index):
            return f"{describe(node.array)}[{describe(node.index)}]"
        if isinstance(node, ast.Unary):
            return f"{node.op} {describe(node.operand)}"
        return type(node).__name__

    def walk(stmts, conditions, loop_depth=0):
        if len(paths) >= limit:
            return
        if not stmts:
            paths.append(list(conditions))
            return
        stmt, rest = stmts[0], stmts[1:]
        if isinstance(stmt, ast.If):
            walk(stmt.then_body + rest,
                 conditions + [describe(stmt.condition)], loop_depth)
            walk(stmt.else_body + rest,
                 conditions + [f"not ({describe(stmt.condition)})"],
                 loop_depth)
        elif isinstance(stmt, ast.While):
            # bounded unrolling: explore exit, one iteration, two iterations
            walk(rest, conditions + [f"exit: not ({describe(stmt.condition)})"],
                 loop_depth)
            if loop_depth < 2:
                walk(stmt.body + [stmt] + rest,
                     conditions + [f"loop: {describe(stmt.condition)}"],
                     loop_depth + 1)
        else:
            walk(rest, conditions, loop_depth)

    walk(fn.body, [])
    return paths


# ----------------------------------------------------------------------
# Bounded exhaustive checking
# ----------------------------------------------------------------------
def _int_domain(fn: ast.Function, name: str, bound: int) -> list[int]:
    env = _seed_intervals(fn)
    iv = env.get(name, Interval(-bound, bound))
    if iv.lo > iv.hi:  # contradictory preconditions
        return [iv.lo]
    lo = max(iv.lo, -bound)
    hi = min(iv.hi, bound)
    if lo > hi:  # requires force values outside the default bound
        lo, hi = iv.lo, min(iv.hi, iv.lo + 2 * bound)
    return list(range(lo, hi + 1))


def _array_domain() -> list[list[int]]:
    arrays: set[tuple] = set()
    for length in range(0, 4):
        for combo in itertools.product(range(-2, 3), repeat=length):
            arrays.add(combo)
    for length in (4, 5):  # sorted arrays (binary-search style inputs)
        for combo in itertools.combinations_with_replacement(range(-2, 4), length):
            arrays.add(combo)
    return [list(a) for a in sorted(arrays, key=lambda t: (len(t), t))]


def verify_function(program: ast.Program, fn: ast.Function,
                    bound: int = 16, max_inputs: int = 200_000) -> VerifyResult:
    obligations = IntervalAnalyzer(fn).analyze()
    paths = symbolic_paths(fn)
    domains: dict[str, list] = {}
    domain_desc: dict[str, str] = {}
    for p in fn.params:
        if p.type_name == "bool":
            domains[p.name] = [False, True]
            domain_desc[p.name] = "bool"
        elif p.type_name.startswith("array"):
            domains[p.name] = _array_domain()
            domain_desc[p.name] = "arrays len<=5, values in [-2,3]"
        else:
            values = _int_domain(fn, p.name, bound)
            domains[p.name] = values
            domain_desc[p.name] = f"int in [{values[0]},{values[-1]}]"

    interp = Interpreter(program, check_contracts=True)
    names = [p.name for p in fn.params]
    tested = 0
    counterexample = None
    total = 1
    for name in names:
        total *= max(len(domains[name]), 1)
    truncated = total > max_inputs

    for combo in itertools.product(*(domains[n] for n in names)) \
            if names else [()]:
        if tested >= max_inputs:
            break
        args = list(combo)
        env = dict(zip(names, args))
        # skip inputs that violate preconditions (caller's obligation)
        try:
            if any(not interp.eval(req, dict(env)) for req in fn.requires):
                continue
        except NorthProofError:
            continue
        tested += 1
        try:
            interp.call(fn.name, [list(a) if isinstance(a, list) else a
                                  for a in args])
        except NorthProofError as exc:
            counterexample = {
                "inputs": {n: v for n, v in zip(names, args)},
                "error": f"{type(exc).__name__}: {exc}",
            }
            break

    notes = []
    if truncated:
        notes.append(f"domain truncated at {max_inputs} inputs")
    if tested == 0:
        notes.append("no inputs satisfied the preconditions in the domain")
    interval_ok = bool(obligations) and all(o.discharged for o in obligations)

    if counterexample is not None:
        status, method = "counterexample", "bounded exhaustive checking"
    elif tested == 0:
        status, method = "unknown", "no admissible inputs in domain"
    elif interval_ok and not truncated:
        status = "proved_interval"
        method = "interval analysis + bounded exhaustive checking"
    else:
        status, method = "proved_bounded", "bounded exhaustive checking"

    return VerifyResult(
        function=fn.name, status=status, method=method,
        domain=domain_desc, inputs_tested=tested,
        paths_explored=len(paths), obligations=obligations,
        counterexample=counterexample, notes=notes)


def verify_program(program: ast.Program, bound: int = 16) -> list[VerifyResult]:
    return [verify_function(program, fn, bound=bound)
            for fn in program.functions]
