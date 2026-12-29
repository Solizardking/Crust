# M3: compiled fictional bounded sample record

Local teaching artifact: an immutable numeric label and step bound, and a fictional reading whose single-step change is checked before recording. The label is NOT an authenticated publisher, account, or price-source identifier. This intentionally does not implement an oracle, external price intake, asset valuation, settlement, funds, or financial permissions. The program is not suitable for use with markets; do not deploy or connect it to a feed.

At pinned base `51cc5d198bd567d684ab4f23488f94421ef79a0d`, with the compiler and verifier trees recorded in the receipt and Z3 5.5.0, the exact compiled-byte check and all seven listed rules passed. ELF: 952 bytes. Two local runs of the deterministic summary matched.

Run `PYTHONPATH=. python3 -B research/percolator-oracle/m3/prove.py > /tmp/fictional-sample-receipt.json` and compare with `receipt.json`. This is a scoped compiler/prover result; no runtime execution, independent reviewer, Lean/executable refinement, or Percolator compatibility is claimed. Security-sensitive source validation remains a separate review requirement.

AI-assisted original research; independent review and owner DCO required.
