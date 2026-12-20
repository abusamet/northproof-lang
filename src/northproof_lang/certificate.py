# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Proof certificates and an independent checker.

The checker does not trust the certificate (or whoever/AI wrote the
code): it re-parses the source, re-runs verification, and only accepts
the certificate if the source hash and every recorded result match.
"""
from __future__ import annotations

import hashlib
import json

from .parser import parse
from .verifier import verify_program

CERT_VERSION = "northproof-cert/1"


def source_hash(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def make_certificate(source: str, bound: int = 16) -> dict:
    program = parse(source)
    results = verify_program(program, bound=bound)
    return {
        "version": CERT_VERSION,
        "source_sha256": source_hash(source),
        "bound": bound,
        "functions": [r.to_dict() for r in results],
        "all_proved": all(r.status.startswith("proved") for r in results),
    }


def check_certificate(source: str, certificate: dict) -> tuple[bool, list[str]]:
    """Independently re-verify. Returns (ok, problems)."""
    problems: list[str] = []
    if certificate.get("version") != CERT_VERSION:
        problems.append("unknown certificate version")
    if certificate.get("source_sha256") != source_hash(source):
        problems.append("source hash mismatch: certificate is for other code")
        return False, problems
    bound = certificate.get("bound", 16)
    fresh = make_certificate(source, bound=bound)
    recorded = {f["function"]: f for f in certificate.get("functions", [])}
    for result in fresh["functions"]:
        name = result["function"]
        if name not in recorded:
            problems.append(f"missing function {name} in certificate")
            continue
        rec = recorded[name]
        if rec.get("status") != result["status"]:
            problems.append(
                f"{name}: status {rec.get('status')!r} != "
                f"recomputed {result['status']!r}")
        if rec.get("counterexample") != result["counterexample"]:
            problems.append(f"{name}: counterexample mismatch")
        if rec.get("inputs_tested") != result["inputs_tested"]:
            problems.append(f"{name}: inputs_tested mismatch")
    if certificate.get("all_proved") != fresh["all_proved"]:
        problems.append("all_proved flag mismatch")
    return (not problems), problems


def certificate_to_json(certificate: dict) -> str:
    return json.dumps(certificate, indent=2, sort_keys=True)
