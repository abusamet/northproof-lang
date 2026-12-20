# Changelog

## 0.1.0 — 2026-12-20

- Initial release: lexer, parser, AST, interpreter with 32-bit safety
  faults, contracts (`requires`/`ensures`/`invariant`/`decreases`).
- Verifier: interval analysis, symbolic path exploration, bounded
  exhaustive checking with counterexamples.
- Proof certificates with independent re-checking.
- Compiler to Python, REPL, CLI (`run`, `verify`, `check-cert`,
  `compile`, `demo`, `examples`, `repl`).
- Verified examples: safe division, array sum, binary search, clamp,
  plus a deliberately buggy counterexample demo.
- Bangla documentation section; navy/gold branding.
