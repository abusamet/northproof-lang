# Research notes — why NorthProof exists

## The trigger

In December 2026 Anthropic open-sourced **Rattle**, a Rust-like,
dependently typed language where functions carry `requires`/`ensures`
contracts, a proof checker (AnTT) verifies them, and a verified backend
aims to carry proofs down to x86-64 machine code. It was released as a
research preview: not maintained, not security audited, known holes,
x86-64 Linux only, and building the compiler takes hours and tens of
gigabytes of RAM.

The idea that matters is not the size of that system. It is the shift in
who you trust:

> When most code is written by an LLM, "the tests pass" is a weak
> answer. Let the AI write the code **and** the contract, then let a
> small checker that trusts neither decide accept or reject.

NorthProof Lang is a small, original, educational take on that idea:
a mini language you can read in an afternoon, where contracts are
first-class and the checker produces either a bounded proof result with
a re-checkable certificate, or a concrete counterexample.

## What already exists (and how this differs)

- **Rattle / AnTT** — full dependent types, end-to-end proof to machine
  code. NorthProof does not compete; it teaches the core loop at toy
  scale with zero dependencies.
- **Dafny, F\*, Why3, SPARK/Ada, Frama-C** — mature contract/verifier
  ecosystems, mostly SMT-backed. NorthProof uses interval analysis plus
  bounded exhaustive checking instead of an SMT solver, so every result
  is explainable and every failure comes with concrete inputs.
- **Property-based testing (Hypothesis, QuickCheck)** — finds
  counterexamples by random sampling. NorthProof enumerates its whole
  stated domain, so "proved_bounded" is exact inside that domain, and
  the domain is printed in the certificate.
- **Rust debug assertions / contracts crates** — runtime checks.
  NorthProof also compiles contracts to Python asserts, but its main
  act happens before execution.

## Design choices

1. **Counterexamples first.** A rejection without concrete failing
   inputs teaches nothing. Every failure returns the exact inputs.
2. **Honest proof levels.** `proved_interval` (abstract interpretation
   discharged the safety obligations), `proved_bounded` (exhaustive
   inside a stated finite domain), `counterexample`, `unknown`.
   Never a bare "verified".
3. **Certificates that re-check.** The certificate pins the source
   hash; the checker re-runs verification from scratch and compares.
   A tampered or stale certificate is rejected.
4. **32-bit integers, no silent wraparound.** Overflow, division by
   zero and out-of-bounds indexing are faults the verifier hunts for.
5. **Zero dependencies.** Python 3.11+ standard library only, so the
   whole trusted base is small enough to audit.

## Limits (read before believing anything)

- Bounded verification is **not** full formal proof. Inputs outside the
  stated domain are not covered; the domain is in the certificate.
- Interval analysis is deliberately simple: no relational domains, so
  obligations like `arr[mid]` with `mid` derived from loop variables
  stay open and fall back to the bounded check.
- No proof to machine code, no memory model, no concurrency, no
  floating point, no strings. Research prototype, not production.

## Sources consulted

- Anthropic Rattle coverage, December 2026 (spinny.dev, codebumble.net,
  blog.johandev.com, explainx.ai) describing the 17 Dec 2026 release,
  contract model, AnTT checker, verified zlib demo and research-preview
  status. Claims about Rattle are those outlets' reporting, not
  independently reproduced here.
- Classic design-by-contract literature (Meyer, Eiffel) and abstract
  interpretation (Cousot & Cousot) for the interval domain.
