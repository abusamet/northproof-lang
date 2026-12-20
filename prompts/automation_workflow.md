# Automation workflow — AI writes, checker decides

A CI-friendly loop for LLM-written NorthProof code:

1. **Generate** — the model writes a `.np` file with contracts
   (see `system_agent.md`).
2. **Verify** — `northproof verify file.np --cert file.cert.json`
   Exit code 0 only when every function is proved.
3. **On counterexample** — feed the concrete failing inputs back to
   the model verbatim. It must fix code or contracts; it may not
   argue with the counterexample.
4. **On proved** — commit source + certificate together.
5. **Re-check in CI** — `northproof check-cert file.np file.cert.json`
   The checker re-runs verification from the source hash; a stale or
   tampered certificate fails the build.
6. **Compile** — `northproof compile file.np --out file.py` for a
   Python version with runtime contract asserts as defence in depth.

Trust model: the model is untrusted, the certificate is untrusted,
only the small checker + interpreter are trusted — and they are
standard-library-only Python you can audit in one sitting.
