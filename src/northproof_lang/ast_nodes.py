# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""AST nodes for the NorthProof language."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Program:
    functions: list["Function"]


@dataclass
class Param:
    name: str
    type_name: str = "int"


@dataclass
class Function:
    name: str
    params: list[Param]
    return_type: str = "int"
    requires: list[Any] = field(default_factory=list)
    ensures: list[Any] = field(default_factory=list)
    body: list[Any] = field(default_factory=list)


# Expressions
@dataclass
class IntLit:
    value: int


@dataclass
class BoolLit:
    value: bool


@dataclass
class Var:
    name: str


@dataclass
class ArrayLit:
    elements: list[Any]


@dataclass
class Unary:
    op: str
    operand: Any


@dataclass
class Binary:
    op: str
    left: Any
    right: Any


@dataclass
class Index:
    array: Any
    index: Any


@dataclass
class Call:
    name: str
    args: list[Any]


# Statements
@dataclass
class Let:
    name: str
    value: Any
    type_name: str | None = None


@dataclass
class Assign:
    name: str
    value: Any


@dataclass
class Return:
    value: Any | None = None


@dataclass
class If:
    condition: Any
    then_body: list[Any]
    else_body: list[Any] = field(default_factory=list)


@dataclass
class While:
    condition: Any
    body: list[Any]
    invariants: list[Any] = field(default_factory=list)
    decreases: Any | None = None


@dataclass
class ExprStmt:
    value: Any
