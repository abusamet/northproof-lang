# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Lexer for NorthProof source code."""
from __future__ import annotations

from dataclasses import dataclass

KEYWORDS = {
    "fn", "let", "return", "if", "else", "while",
    "requires", "ensures", "invariant", "decreases",
    "true", "false", "and", "or", "not",
}

MULTI = ("->", "==", "!=", "<=", ">=")
SINGLE = set("+-*/%<>=(){}[],:;")


class LexError(Exception):
    pass


@dataclass
class Token:
    kind: str  # INT, IDENT, KEYWORD, SYMBOL, EOF
    value: str
    line: int
    col: int


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i, line, col = 0, 1, 1
    n = len(source)
    while i < n:
        ch = source[i]
        if ch in " \t\r":
            i += 1
            col += 1
            continue
        if ch == "\n":
            i += 1
            line += 1
            col = 1
            continue
        if ch == "#":
            while i < n and source[i] != "\n":
                i += 1
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end == -1:
                raise LexError(f"unterminated block comment at {line}:{col}")
            segment = source[i:end + 2]
            line += segment.count("\n")
            i = end + 2
            continue
        if ch.isdigit():
            j = i
            while j < n and (source[j].isdigit() or source[j] == "_"):
                j += 1
            tokens.append(Token("INT", source[i:j].replace("_", ""), line, col))
            col += j - i
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            word = source[i:j]
            kind = "KEYWORD" if word in KEYWORDS else "IDENT"
            tokens.append(Token(kind, word, line, col))
            col += j - i
            i = j
            continue
        matched = False
        for sym in MULTI:
            if source.startswith(sym, i):
                tokens.append(Token("SYMBOL", sym, line, col))
                i += len(sym)
                col += len(sym)
                matched = True
                break
        if matched:
            continue
        if ch in SINGLE:
            tokens.append(Token("SYMBOL", ch, line, col))
            i += 1
            col += 1
            continue
        raise LexError(f"unexpected character {ch!r} at {line}:{col}")
    tokens.append(Token("EOF", "", line, col))
    return tokens
