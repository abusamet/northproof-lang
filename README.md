<p align="center">
  <img src="assets/banner.svg" alt="NorthProof Lang" width="100%">
</p>

<h1 align="center">NorthProof Lang</h1>

<p align="center"><b>A verified mini-language where the checker refuses to trust the code — or the AI that wrote it.</b></p>

<p align="center">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-C9A227">
  <img alt="CI" src="https://img.shields.io/badge/CI-GitHub%20Actions-0A1F44">
  <img alt="Version" src="https://img.shields.io/badge/version-0.1.0-C9A227">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-0A1F44">
  <img alt="PRs Welcome" src="https://img.shields.io/badge/PRs-welcome-C9A227">
</p>

## Why this exists

In December 2026 Anthropic released **Rattle**, a Rust-like verified
language built on one thesis: when LLMs write most code, trust has to
come from machine-checked contracts, not from tests or vibes. Rattle is
a research preview that takes hours and tens of gigabytes to build.

**NorthProof Lang** is the same idea at teaching scale: an original,
zero-dependency mini-language in Python where every function carries
`requires` / `ensures` contracts, and a small checker either proves
safety inside a stated domain — or hands you the exact inputs that
break your code.

```text
fn safe_div(a: int, b: int) -> int
    requires b >= 1
    requires a >= 0
    ensures result >= 0
    ensures result <= a
{
    return a / b;
}
```

Remove the `requires b >= 1` line and the checker rejects it:

```text
[FAIL] buggy_div: counterexample (bounded exhaustive checking; 17 inputs, 1 paths)
       counterexample: {'inputs': {'a': -16, 'b': 0},
                        'error': 'DivisionByZeroFault: division by zero'}
```

## Key features

- **Contracts first** — `requires`, `ensures`, loop `invariant`,
  `decreases` variants, checked at runtime and by the verifier.
- **Interval analysis** — abstract interpretation discharges div-zero,
  index and overflow obligations when it can (`proved_interval`).
- **Symbolic path exploration** — branch/loop path conditions with
  bounded unrolling.
- **Bounded exhaustive checking** — every admissible input in a stated
  finite domain is executed; failures return concrete counterexamples
  (`proved_bounded` is exact inside that domain, and says so).
- **Proof certificates** — JSON pinned to the source hash; an
  independent checker re-verifies from scratch and rejects tampered or
  stale certificates.
- **Full toolchain** — lexer, parser, AST, interpreter, compiler to
  Python (contracts become asserts), REPL, CLI.
- **Verified examples** — binary search, array sum with invariant,
  safe division, clamp — plus a deliberately buggy file the checker
  must reject.
- **Bangla docs** — বাংলা সংক্ষেপ in
  [docs/language.md](docs/language.md).
- **Zero dependencies** — Python 3.11+ standard library only. The whole
  trusted base fits in one sitting.

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="NorthProof architecture" width="100%">
</p>

Source → lexer/parser → typed AST → two independent engines
(interval analysis; symbolic paths + bounded exhaustive execution) →
proved result with certificate, or a counterexample. The interpreter
and Python compiler share the same AST and contract semantics.

## Quick start

Not on PyPI. From a checkout:

```bash
git clone https://github.com/abusamet/northproof-lang.git
cd northproof-lang
export PYTHONPATH=src

python3 -m northproof_lang demo
python3 -m northproof_lang run examples/binary_search.np binary_search '[1,3,5,7,9]' 7
# 3

python3 -m northproof_lang verify examples/safe_division.np --cert safe.cert.json
# [OK ] safe_div: proved_interval (interval analysis + bounded exhaustive checking; 272 inputs, 1 paths)

python3 -m northproof_lang check-cert examples/safe_division.np safe.cert.json
# certificate ACCEPTED (independently re-verified)

python3 -m northproof_lang verify examples/buggy.np   # exits 1 with a counterexample
python3 -m northproof_lang compile examples/clamp.np --out clamp.py
python3 -m northproof_lang repl
```

Or install the CLI from the checkout: `pip install .` then
`northproof demo`.

Library use:

```python
from northproof_lang import parse, verify_program, make_certificate, check_certificate

source = open("examples/safe_division.np").read()
for result in verify_program(parse(source)):
    print(result.function, result.status, result.inputs_tested)

cert = make_certificate(source)
ok, problems = check_certificate(source, cert)
assert ok, problems
```

## Proof levels — honest labels

| Status | Meaning |
|---|---|
| `proved_interval` | Interval analysis discharged every safety obligation it could see; bounded check also passed. |
| `proved_bounded` | Exhaustively checked every admissible input **inside the stated domain** (printed in the result/certificate). |
| `counterexample` | Concrete inputs that break a contract or safety rule. |
| `unknown` | No admissible inputs in the domain — nothing was proved. |

## Agentic prompts & automation

- [prompts/system_agent.md](prompts/system_agent.md) — system prompt
  for an LLM writing NorthProof contracts it cannot sweet-talk past
  the checker.
- [prompts/automation_workflow.md](prompts/automation_workflow.md) —
  generate → verify → counterexample feedback → certificate in CI.

## Honest limitations

Research prototype, not production. Bounded verification is **not**
full formal proof: inputs outside the stated domain are uncovered,
interval analysis has no relational domain (loop-derived indices stay
open obligations), and there is no proof down to machine code, no
floating point, strings, concurrency or memory model. Rattle-scale
end-to-end verification is a different beast; NorthProof teaches and
prototypes the core loop. See [docs/research.md](docs/research.md).

## Roadmap

- Relational interval refinement for loop indices
- SMT-backed obligation discharge (optional, off by default)
- String and record types; sortedness as a checkable predicate
- Certificate format v2 with per-obligation proof terms

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests:
`PYTHONPATH=src python3 -m unittest discover -s tests`

## License

MIT © 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
