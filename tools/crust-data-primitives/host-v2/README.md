# Host-Crust bounded JSON and SHA-256 v2

This is a separate experiment on #658. It targets the **unmerged** host byte-slice/loop dialect from #510 at 97d18d8db6a856982c219bc36029c0451f1e1a6a. The base core language, Solana backend and Lean backend do not support this syntax. No upstream source is vendored or relicensed.

- `json_profile.crust`: validates complete ASCII JSON documents (arrays, objects, strings without escapes, canonical unsigned u64 numbers, true/false/null); rejects duplicate keys within an object, trailing data/commas and invalid syntax. Explicit maximum 32 KiB input, 32 nested containers, 1,024 simultaneously retained keys. No Unicode/escape decoding, signed integers, floats, exponent tokens, object extraction or canonicalization. A return of 0 or CrustTrap means refusal.
- `sha256.crust`: complete single-shot SHA-256 for byte slices of length 0–4096, with padding, all 64 rounds, native Crust word arithmetic and schedule/state buffers. No production crypto claim, streaming interface, constant-time guarantee, compiler proof or deployment.
- `replay_v2.py`: independent Python oracles, standard SHA-256 examples and seeded padding boundary tests, and native validation/hash replay over canonical serialized MPL-02 records. Python still loads, canonicalizes and sorts the records: this is **not** an end-to-end native directory schema/query replay. The original fixture includes unsupported signed numeric input and remains unchanged.

## Reproduce

From a clean checkout of Crust at the pinned compiler snapshot b7764a5b8e0cd3c40bcbcb6f1323f62c5dbdd008, obtain the exact #510 host.py and lower_u64.py at 97d18d8db6a856982c219bc36029c0451f1e1a6a into the replay directory's pinned/ folder (respect their existing license), and the public fixture from rozetkaaaa/Crust at 4607cfe7d0315dec2e79977caee02b36a19cfbf0 into mpl02-fixtures.json. Verify SHA-256 before executing; no automatic network access.

- pinned/host.py: add89f96a868585ef12bc22caf701b3d794a30ba00bb5b037f420f904d7d9f88
- pinned/lower_u64.py: f1e9cb86b6b1b31b332ddb8aed9ce756f63494023d5e0afcbe20344183092925
- mpl02-fixtures.json: 0b52de2a87412b80bd794c5962b1abea5e98739f0db37611de7865b136b7667c

Run `PYTHONPATH=/path/to/pinned/core-checkout python3 -B replay_v2.py` and compare to receipt_v2.json. These checks use the host reference interpreter only; emitted LLVM machine code has not been independently replayed.

Next: add escape/UTF-8 support, signed number recognition with policy-level integer refusal, native value extraction and canonical serializer, bounded directory ID set and URI matching, and run the original 31 fixture/query checks and seven controls through the native byte-level path. Independent review and narrower proof obligations before treating this as production code.

## Local result

632 JSON cases, 371 accepted and 261 refused, all agree with independent oracle; 21 SHA-256 vectors matched; oversize refused. Six valid and twelve malformed MPL-02 records replayed, plus the exact canonical directory root 76bdc118cb3f5c2d2a7291a809a36d6d72eba9cfa335d1224126743f44b16fbf. See receipt_v2.json.
