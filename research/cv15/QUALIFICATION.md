# CV-15 to CV-17 qualification checklist

Status: bounded local evidence only. Public voting and deployment remain disabled.

## Runtime instruction coverage (CV-15)
- Inventory the pinned Agave 4.5.2 runtime's supported instruction, account, transaction and loader families. Keep an explicit supported/unsupported matrix and preserve existing proof scopes.
- Measure ordinary positive conformance for each implemented family using a pinned isolated reference. Record version, feature set, fixtures, output state, fee/compute accounting and coverage denominator. Do not count unimplemented families as passes.
- Independently review the runtime interface, state transitions, persistence and integration before expanding the claim.

## Independently derived state and bank hashes (CV-15)
- Derive complete runtime-owned state from the same explicit starting state and ordinary ordered local inputs as Agave; do not populate later candidate state using reference outputs.
- Compare all represented account and runtime fields and independent commitments at each checkpoint, retain exact hashes and report divergences. A hash of a reference-supplied snapshot is a separate evidence class.
- Qualification requires complete independently produced state and commitment parity under the declared reference configuration; the CV-15 combined evidence is not that gate.

## Reviewed private consensus qualification (CV-16 and CV-17)
- Document the reference consensus protocol and safety/liveness requirements, review with an independent protocol expert, and record assumptions and unsupported cases.
- Once the runtime and protocol review gates pass, use an isolated, owner-controlled private test environment with disposable identities and fictional assets. Evaluate ordinary agreement, state continuity and clean restart recovery. Record source/version pins and repeatable receipts.
- Independent reviewers must confirm the actual implementation and results. Do not authorize public votes, keys, stake, deployment or real assets. Devnet and mainnet readiness are separate decisions.

References: #1087, #1079, #1095, #1097. The Percolator compatibility lane begins only once the relevant runtime features are qualified.
