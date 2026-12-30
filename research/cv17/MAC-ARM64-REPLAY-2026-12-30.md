# Owner-operated Darwin ARM64 replay of CV-17 and CV-STATE-01

Date: 2026-12-30, identity captured 22:27:39 UTC. Owner supplied terminal output from an independent Mac checkout. Receipt hashes were independently recomputed from the pinned Git blobs on a separate host and matched the owner's printed SHA-256 values. This is owner-operated cross-platform reproduction, not a new Agave capture, whole-bank hash, snapshot authentication, or public validator qualification.

## Exact pins and environment

- Latest integrated CV-17: [#1286](https://github.com/Solizardking/Crust/pull/1286), `4688c82c35249d7a468da4e9e2c33b70c03b08f9`.
- Historical Webski CV-STATE-01: [#1259](https://github.com/Solizardking/Crust/pull/1259), `a03c9e8bae2ed2fc8b62f566e32207cb7c8d71a6`.
- Darwin arm64; Python 3.13.18; blake3 1.0.8, jsonalias 0.1.1, solders 0.29.0, typing_extensions 4.16.0, z3-solver 5.5.0.0, zstandard 0.26.0.
- Frozen reference Agave 4.5.2. No new public transaction, signing, deployment or vote.

## Observed output

| Check | Owner Mac observation |
|---|---|
| Latest integrated 68-block replay | 168/168 matched, 0 different, 0 unsupported, 0 blocked; 66 nonempty, 28 multi-transaction blocks, 236 events |
| Scoped account state at slot 72 | 30/30, 0 stale; status/error/fee/CU comparisons 168 each |
| Recent blockhashes | 73/73 |
| Latest CV-17 test discovery | 54/54 passed in 9.545s, including Memo 3,225 CU |
| Original CV-STATE-01 exact-head suite | 21/21 in 8.198s |
| Latest receipt | cmp byte-identical; SHA-256 `d8890b380fe2f157eed4d433ebe164a9d4a1ae7281d0f9742d36609421fb23d1` |
| Original receipt | cmp byte-identical; SHA-256 `696523317d1d09b2e4dd3ab6625ae8cad1a8283857a36db6a22f480252f99fd1` |
| Original JSONL | cmp byte-identical; SHA-256 `392f6b7de23e11dc568d2b805f88b0e2ce8a381f6cb6086a583ebd1b2e850a35` |

The latest receipt reports output SHA-256 `667894ec412b5ebd4cec160f568c119f21343c601fa3c8af0887dccfdde1a985` and final-state SHA-256 `9caa6617e15962b8d509a80559a7751114d387dc483c9e92c5ed704e61726738`.

### Historical receipt check on newer tree

Running the original suite against the *newer* #1286 tree initially yielded 20/21 (one receipt equality failure). The only differing receipt field was source_sha256, with two individual source pins changed:

| Path | Original | Newer |
|---|---|---|
| research/cv16/bank.py | 0bdcc80fae481249b766b06078b9580762fd6a33a335ec9e1e388c78aa0978d9 | d8f4bc708dfb8dc288fe5bcfb19740db78ce26e434808b01bbe947f79ccdfe64 |
| research/cv16/sbpf.py | 4b9d830da906e7c39214c34d509f43a1c96ceb912a549301891f64f273f9e39e | 0632668378594c2f31e4c9e577c8082e3661a3e13e0e75d62977e7e16dbdc689 |

No other receipt field differed. The frozen CV-STATE-01 directory is unchanged between pins; the original test correctly fails when source hashes change. Replaying at the original exact head passed and both original files matched byte-for-byte. Do not alter historical receipt or suppress the mismatch.

## Reproduce

In clean worktrees at the pins above (Python 3.13), install `native/requirements-install.lock` with hashes and `research/cv_state_01/requirements.txt`. On the latest tree:

```sh
PYTHONPATH=.:sdk/python python -B -m research.cv17.block_replay > /tmp/cv17-mac-replay.json
cmp /tmp/cv17-mac-replay.json research/cv17/block-replay-receipt.json
shasum -a 256 /tmp/cv17-mac-replay.json
PYTHONPATH=.:sdk/python python -B -m unittest discover -s research/cv17 -v
```

On the original pinned #1259 tree:

```sh
PYTHONPATH=.:sdk/python python -B -m research.cv_state_01.pilot --output /tmp/cvstate-original-mac.jsonl > /tmp/cvstate-original-mac.json
cmp /tmp/cvstate-original-mac.json research/cv_state_01/receipt.json
cmp /tmp/cvstate-original-mac.jsonl research/cv_state_01/crust-output.jsonl
shasum -a 256 /tmp/cvstate-original-mac.json /tmp/cvstate-original-mac.jsonl
PYTHONPATH=.:sdk/python python -B -m unittest research.cv_state_01.test_pilot -v
```

The four printed hashes (including output/state digests from latest receipt) substantiate exact reproduction of the scoped local evidence. The 75 passing tests are across two separate pins; not a single combined suite. Seven runtime-owned accounts outside modeled scope remain excluded from full-bank equality. No consensus, voting, public network or release readiness claim. Hosted CI remains unresolved. AI-assisted summary of owner-provided outputs; human DCO pending.
