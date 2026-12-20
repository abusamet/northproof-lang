# Contributing

Thanks for helping NorthProof grow.

## Ground rules

- Zero runtime dependencies. Python 3.11+ standard library only.
- Honest proof labels: never claim more than the checker proved.
- Every verifier change needs a test with a counterexample or a proof.
- Sample data must be fictional.

## Setup and tests

```bash
export PYTHONPATH=src
python3 -m unittest discover -s tests
python3 -m northproof_lang demo
```

## Pull requests

Describe the language/verifier change, the proof level affected, and
paste the checker output for any new example.
