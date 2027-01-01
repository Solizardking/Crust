# Bounded JSON and SHA-256 stdlib primitives (research)

Motivation: #639/MPL-02 uses Python/JavaScript for JSON and hashing. In particular Node accepts JSON token 1.0 as an integer-valued number while Python distinguishes that lexical float from an integer. The native core presently exposes scalar u64/bool/str, not a complete byte-buffer parser or digest API.

This experimental first step adds a canonical unsigned integer lexical-state transition and checked digit accumulation, plus SHA-256 32-bit modular addition, rotation/shift and XOR primitives expressed entirely in native Crust scalar arithmetic. It is not yet a full JSON parser, SHA-256 digest implementation, crypto library or formal proof. No host projection removal is claimed.

Run from repository root:
    PYTHONPATH=. python3 -B tools/crust-data-primitives/replay.py

Pinned local compiler snapshot b7764a5: 2,005 finite cases matched a Python oracle across the Crust interpreter and generated Python backend. Tests include integer notation, overflow, invalid syntax, 32-bit boundaries and fixed-seed word arithmetic. The oracle tests a deliberately bounded lexical fragment, not generic JSON or application schema.

Next steps:
- define bounded byte slices, explicit input/depth/token/count caps, UTF-8 validation, canonical integer lexemes and duplicate-key rejection; never silently coerce a float or overflow.
- implement bounded JSON tokenization, parser and canonicalization in a reviewed host-Crust profile, including escape/Unicode tests and deterministic failures. Compare with independent strict parsers.
- add reviewed u32/bitwise operations with defined shifts and overflow semantics; implement SHA-256 padding, message schedule, compression and stream state; independently verify against NIST known-answer vectors and hashlib/OpenSSL.
- implement bounded dynamic set and URI slices, with unique IDs and explicit no-network semantics.
- reproduce MPL-02's whole original fixture corpus from native bytes, preserving the prior contributor's scope and eligibility. Publish source/fixture hashes, generated artifacts, independent parity, negative controls and unsupported cases; establish proof scope separately.
