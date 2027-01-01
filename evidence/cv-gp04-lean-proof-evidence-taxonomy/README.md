# CV-GP-04 — Lean proof evidence taxonomy

Bounty: [#1124](https://github.com/Solizardking/Crust/issues/1124) (Wave A,
master #1120). Offline documentary work only: this note classifies evidence
that already exists in public Crust/Lean receipts. It adds **no new proof, no
consensus implementation, no live transaction, deployment, signing, or funds
movement**, and it makes no payout claim.

Pinned source revision for every file cited below:
`5a90d3a2ef8de8114c52ff8b432953680f492bb6` (merge of PR #1188, which
activated this slot). File hashes are in [`manifest.json`](manifest.json);
recompute them offline with `sha256sum` — no network is needed. A pinned
offline check command is given under "Reproduce the manifest check" below.

## The four layers

A claim about a Crust program can sit in four different layers. Evidence in
one layer does not automatically transfer to the next; each transfer needs
its own named check. The existing evidence schema
(`evidence/evidence-v1.schema.json`, `solana-evidence/v1`) already encodes
part of this split in its `kind` field; this taxonomy names the layers and
the gaps between them.

### 1. Mathematical statement

A proposition about a *model*: definitions plus a theorem statement, e.g.
`Crust.Token.conserves` in `CrustToken.lean` — under `allowed max b r a n`,
`b - a + (r + a) = b + r`. The file itself states the boundary in a comment:
"Model-level arithmetic only. This is not a proof of the codec, the
compiler, signature verification, account authority or a Solana VM."

- Shows: what would have to hold, in the model's own vocabulary.
- Does not show: that the statement is true (that is layer 2), that the model
  matches any deployed program (layer 3), or that anything ran (layer 4).
- Failure mode: a vacuously true or mis-stated proposition — e.g. hypotheses
  that can never hold, or a definition (`allowed`) weaker than the real
  guard it is meant to mirror.

### 2. Kernel check

Lean's kernel accepts a proof term for the statement, under the pinned
toolchain (`lean-toolchain`: `leanprover/lean4:v4.36.0`). In evidence records
this is `kind: "lean_theorem"` with `status: "local_checked"`, e.g.
`evidence/records/pq-registry-gate.json` ("Model only: gateError accepts
exactly when the bindings hold, …") and
`evidence/records/solana-zcash-bridge-model.json`.

- Shows: the statement follows from the definitions and the axioms actually
  used, assuming the kernel and toolchain are sound.
- Does not show: that the definitions capture the intended system, that no
  extra axioms crept in (that needs an axiom audit; `CONTRIBUTING.md`
  requires one for proof changes, without naming a specific audit file), or
  anything about compiled bytes.
- Failure mode: `sorry`/extra axioms, a different toolchain than pinned, or
  checking a different file than the one hashed in the record.

### 3. Compiled-byte correspondence

A named check tying the model/source to exact compiled bytes. In the schema
this layer holds two different kinds, and they must not be read as one
claim:

- `bytecode_proof` — "named rules hold for exact program bytes, under stated
  assumptions". This is a scoped correctness claim about specific bytes: the
  bytes named by hash satisfy the rules named, under the assumptions stated,
  and nothing beyond those rules, bytes, or assumptions.
- `artifact_correspondence` — "two artifacts were tied together by a stated
  check". This is an identity/linkage claim only: it shows the two artifacts
  correspond as checked (e.g. same hash chain), and, per
  `evidence/README.md`, it does not show either artifact is correct.
  Correspondence alone never establishes correctness of the bytes, the
  source, or the rules.

`evidence/records/pq-stack-link.json` is the worked example of chaining:
a `lean_theorem` entry for the gate model next to a `bytecode_proof` entry,
each with its own artifacts and hashes, rather than one blended claim.

- Shows (`bytecode_proof`): the specific bytes named by hash satisfy the
  specific rules named, under the assumptions stated.
- Shows (`artifact_correspondence`): only that the named artifacts are the
  ones tied together by the stated check.
- Does not show: rules that were not named, bytes other than the hashed
  ones, correctness from correspondence alone, or that the deployed program
  is those bytes.
- Failure mode: hash drift (rebuilt artifact ≠ hashed artifact), or reading
  correspondence ("these two artifacts match") as correctness ("this
  artifact is right").

### 4. Runtime evidence

Observations from execution: `local_replay`, `measured_cost`, and
`rpc_receipt` in the schema are records of something that actually ran.
`static_cost` is different: it is a count derived statically from the
artifact, not an executed observation, so it belongs next to this layer as a
cost estimate, not inside it as runtime evidence — no run, cluster, or
fixture behaviour can be read from a static count. `evidence/README.md`
bounds each executed kind: a replay or measured cost is "one run or count",
not "the network's cost"; an RPC receipt is "what a devnet RPC returned",
not "independent proof of inclusion".

- Shows: what happened in that run, on that cluster/fixtures, at that time
  (for `static_cost`: only the statically counted cost figure itself).
- Does not show: behaviour on other inputs, other clusters, or under
  adversarial conditions; a successful run is not a proof, and a static
  count is not a run at all.
- Failure mode: fixture cherry-picking, stale cluster state, promoting a
  devnet observation into a mainnet guarantee, or citing a `static_cost`
  count as if the program had been executed and measured.

## Glossary (traceable)

| Term | Layer | Anchor in this repo at the pinned revision |
|---|---|---|
| model | 1 | `CrustToken.lean`, `PqShield.lean`, `Protection.lean`, `Receipt.lean` definitions + theorem statements |
| theorem statement | 1 | e.g. `Crust.Token.conserves`, `PqShield.requires_pq` |
| kernel check | 2 | `kind: "lean_theorem"`, `status: "local_checked"` in `evidence/records/*.json` |
| pinned toolchain | 2 | `lean-toolchain` (`leanprover/lean4:v4.36.0`) |
| axiom audit | 2 | required by `CONTRIBUTING.md` proof-change guidance (which does not name a specific audit file); `prover/lean_audit.lean` is one such audit tool in-tree |
| bytecode proof | 3 | `kind: "bytecode_proof"` entries, e.g. in `evidence/records/pq-stack-link.json`; scoped rules over exact bytes |
| artifact correspondence | 3 | `kind: "artifact_correspondence"`; identity/linkage only, bounded in `evidence/README.md`; does not establish correctness |
| receipt | 3–4 | program receipt JSON hashed inside evidence records; `Receipt.lean` models receipt binding |
| local replay / measured cost | 4 | `kind: "local_replay"`, `"measured_cost"` — executed observations |
| static cost | 4-adjacent | `kind: "static_cost"` — statically derived count, not an executed observation |
| RPC receipt | 4 | `kind: "rpc_receipt"`; devnet-only bound in `evidence/README.md` |
| evidence record | meta | `evidence/evidence-v1.schema.json`; `authorization` is always `false` |
| source_commit | meta | commit the checked work started from; hashes say exactly what was checked |

## How to read a claim, in order

1. Which layer is the claim in? Quote the exact statement, not a paraphrase.
2. What is the evidence `kind`, and does its bound in `evidence/README.md`
   cover the claim as worded?
3. Are the artifacts hashed, and do the hashes match the files at the cited
   revision? (`manifest.json` here; `scripts/check_evidence.py` for records.)
4. What assumptions are stated (toolchain pin, axioms, cluster, fixtures)?
5. Which layer transfer is being assumed without a named check? That gap —
   not the checked layer — is where review should focus.

## Reproduce the manifest check (offline, pinned)

From the repository root, on a checkout whose cited files are at the pinned
revision `5a90d3a2ef8de8114c52ff8b432953680f492bb6` (plus this folder), with
no network:

```sh
python3 - <<'PY'
import hashlib, json, pathlib
m = json.load(open("evidence/cv-gp04-lean-proof-evidence-taxonomy/manifest.json"))
assert m["source_commit"] == "5a90d3a2ef8de8114c52ff8b432953680f492bb6"
for a in m["artifacts"]:
    b = pathlib.Path(a["path"]).read_bytes()
    assert len(b) == a["bytes"], a["path"]
    assert hashlib.sha256(b).hexdigest() == a["sha256"], a["path"]
print(f"OK {len(m['artifacts'])}/{len(m['artifacts'])} manifest entries verified offline")
PY
```

## Limitations

- Documentary only: no theorem was re-proved and no receipt was re-run for
  this note; statuses such as `local_checked` are quoted from the existing
  records, not independently reproduced here.
- The taxonomy classifies evidence kinds that exist in this repo today; it
  does not certify that any specific record is complete or correct.
- Kernel soundness, compiler correctness, and cluster behaviour are assumed
  exactly where the underlying records assume them; nothing here strengthens
  those assumptions.
- Hashes pin files at the revision above. Later edits to those files make
  this manifest stale by design; regenerate it rather than editing hashes by
  hand.

## Independent review

Requested from a reviewer other than the author: check (a) each glossary
anchor exists at the pinned revision, (b) the layer bounds match
`evidence/README.md` and the schema kinds, (c) manifest hashes recompute,
and (d) no sentence in this note promotes model/runtime evidence into a
deployed-code or mainnet claim. Review outcome should be recorded on the PR,
not in this file.

## Disclosure

AI-assisted drafting and hash computation, human-directed; DCO sign-off on
the commit. No third-party code or text was copied; all citations are to
files in this repository at the pinned revision.
