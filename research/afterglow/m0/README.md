# Crust Afterglow M0 — abstract quorum arithmetic

This runnable starter is **offline and fictional**. It is not an Alpenglow implementation, BLS verifier, authenticated stake table, light client or a consensus safety/liveness proof. It establishes six machine-checked weighted quorum lemmas over a list of weight/membership entries, and a separate strict Python evidence checker, with no proof of executable correspondence between them yet. The 80% and 60% profiles are abstract, not wire certificate types. No keys, signing, sending, RPC or funds. No mainnet voting.

## Reproduce

```sh
lean --version  # Lean 4.36.0
lean lean/Afterglow.lean
python3 -B -m unittest -v test_evidence
sha256sum -c SHA256SUMS  # Mac: shasum -a 256 -c SHA256SUMS
```

6/6 theorem declarations accepted by Lean 4.36.0, axiom report in `lean-audit.log` (only propext and Quot.sound). 6/6 Python tests including 65,536 enumerated weighted membership configurations, wrong domain, slot and weight, duplicates and forged status controls. The test input space is small and synthetic; this is not a universal runtime proof. The checker requires out-of-band expected context, and refuses changed evidence, but a caller-supplied expected hash is not a trust root or proof. Its verdicts explicitly never assert finality or crypto authentication. The model presumes membership positions are unique in an already authenticated common stake universe; do not infer it proves freshness or signatures.

Next: pin current Agave/Votor, actual codec and verifier; obtain authentic certificate and epoch stake evidence; prove exact implementation correspondence and protocol-specific safety/liveness on top of this arithmetic. See `afterglow.md` for the agent mission.
