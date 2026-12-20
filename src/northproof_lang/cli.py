# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Abu Samet Ibna Haque
"""Command-line interface: run, verify, compile, certify, repl, demo."""
from __future__ import annotations

import argparse
import json
import sys

from .certificate import certificate_to_json, check_certificate, make_certificate
from .compiler import compile_to_python
from .examples import EXAMPLES
from .interpreter import Interpreter, NorthProofError
from .parser import ParseError, parse, parse_expression
from .verifier import verify_program

__version__ = "0.1.0"


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _print_results(results) -> None:
    for r in results:
        mark = "OK " if r.status.startswith("proved") else "FAIL"
        print(f"[{mark}] {r.function}: {r.status} "
              f"({r.method}; {r.inputs_tested} inputs, "
              f"{r.paths_explored} paths)")
        for ob in r.obligations:
            state = "discharged" if ob.discharged else "open"
            print(f"       obligation {ob.kind}: {state} — {ob.detail}")
        if r.counterexample:
            print(f"       counterexample: {r.counterexample}")
        for note in r.notes:
            print(f"       note: {note}")


def cmd_run(args) -> int:
    program = parse(_read(args.file))
    call_args = [json.loads(a) for a in args.args]
    result = Interpreter(program).call(args.function, call_args)
    print(json.dumps(result))
    return 0


def cmd_verify(args) -> int:
    source = _read(args.file)
    program = parse(source)
    results = verify_program(program, bound=args.bound)
    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2))
    else:
        _print_results(results)
    if args.cert:
        cert = make_certificate(source, bound=args.bound)
        with open(args.cert, "w", encoding="utf-8") as fh:
            fh.write(certificate_to_json(cert))
        print(f"certificate written to {args.cert}")
    return 0 if all(r.status.startswith("proved") for r in results) else 1


def cmd_check_cert(args) -> int:
    source = _read(args.file)
    certificate = json.loads(_read(args.certificate))
    ok, problems = check_certificate(source, certificate)
    if ok:
        print("certificate ACCEPTED (independently re-verified)")
        return 0
    print("certificate REJECTED:")
    for problem in problems:
        print(f"  - {problem}")
    return 1


def cmd_compile(args) -> int:
    program = parse(_read(args.file))
    code = compile_to_python(program)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(code)
        print(f"wrote {args.out}")
    else:
        print(code)
    return 0


def cmd_demo(args) -> int:
    print("NorthProof Lang demo — contracts the checker refuses to trust\n")
    for name, source in EXAMPLES.items():
        print(f"== {name} ==")
        results = verify_program(parse(source))
        _print_results(results)
        print()
    print("buggy_div is rejected with a counterexample, as it must be.")
    return 0


def cmd_examples(args) -> int:
    for name in EXAMPLES:
        print(name)
    return 0


def cmd_repl(args) -> int:  # pragma: no cover - interactive
    print("NorthProof REPL. Type an expression, 'let x = 1', or :quit")
    env: dict = {}
    interp = Interpreter(parse("fn _noop() -> int { return 0; }"))
    while True:
        try:
            line = input("np> ").strip()
        except EOFError:
            print()
            return 0
        if line in (":quit", ":exit", "quit"):
            return 0
        if not line:
            continue
        try:
            if line.startswith("let "):
                name, _, expr = line[4:].partition("=")
                env[name.strip()] = interp.eval(
                    parse_expression(expr.strip()), env)
                print(env[name.strip()])
            else:
                print(interp.eval(parse_expression(line), env))
        except (NorthProofError, ParseError) as exc:
            print(f"error: {exc}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="northproof",
        description="NorthProof Lang: contracts + bounded verification")
    parser.add_argument("--version", action="version",
                        version=f"northproof {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="run a function")
    p.add_argument("file")
    p.add_argument("function")
    p.add_argument("args", nargs="*", help="JSON-encoded arguments")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("verify", help="verify contracts and safety")
    p.add_argument("file")
    p.add_argument("--bound", type=int, default=16)
    p.add_argument("--json", action="store_true")
    p.add_argument("--cert", help="write a proof certificate JSON here")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("check-cert", help="independently check a certificate")
    p.add_argument("file")
    p.add_argument("certificate")
    p.set_defaults(func=cmd_check_cert)

    p = sub.add_parser("compile", help="compile to Python")
    p.add_argument("file")
    p.add_argument("--out")
    p.set_defaults(func=cmd_compile)

    p = sub.add_parser("demo", help="verify the bundled examples")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("examples", help="list bundled examples")
    p.set_defaults(func=cmd_examples)

    p = sub.add_parser("repl", help="interactive expression REPL")
    p.set_defaults(func=cmd_repl)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (NorthProofError, ParseError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
