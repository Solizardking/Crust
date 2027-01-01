# Crust elastic-unit research: original score bookkeeping

A standalone educational example inspired by the general idea of changing outstanding units. It does not implement reBase, its price or supply policy, its account layout, any external protocol, economic incentives, token operations or actual staking. No network, wallet, CPI, real funds or deployment. `devnet` in the receipt selects a compiler account-layout profile, not a deployment.

## Existing work and roadmap

- [#821](https://github.com/Solizardking/Crust/pull/821) is the earlier merged fictional return-all accounting exercise (13 scoped Crust rules, 5 Lean theorems).
- [#820](https://github.com/Solizardking/Crust/issues/820) is independent documentary assurance for public reBase claims, separate from this prototype. [#836](https://github.com/Solizardking/Crust/pull/836) is a pending contributor matrix, not accepted evidence.
- [reBase's published repository](https://github.com/rebasedag/rebase-protocol) describes an elastic-supply design and farm accounting. Its model proofs are not claimed equivalent to the compiled code. This research does not copy or validate that implementation, or assess deployed authorities.

A prospective Crust-native system would need independently reviewed requirements, accounting and rounding proofs, failure semantics, separate custody and oracle boundaries, exact-byte correspondence, runtime review and independent audit before considering even a test-network integration. This folder implements only the fictional score model.

## Scope
A score pool has a lifetime issuance cap, outstanding fictional score units, and retired units. The authorized owner can award within the cap and retire up to the remaining units. Retired plus outstanding equals issued. The mathematical model uses natural numbers; it does not model signatures, account layouts, bounded arithmetic, Solana execution or availability. The compiled-byte checker covers the written Crust rules and modeled instructions, under the limitations in the receipt; it is not a Lean refinement theorem or security audit.

## Reproduction (local only)
At Crust main pin `114429b35cb8dc6febba1b0e66a52e53c2110131` with Crust 0.1.0 and Z3 5.5.0:

```
./crust program research/defai/fictional-elastic-units/elastic_units.crust --network devnet --out-dir /tmp/elastic-units-build
./crust program research/defai/fictional-elastic-units/elastic_units.crust --receipt research/defai/fictional-elastic-units/build/elastic_units.proof.json
```

Observed on Linux: 21/21 scoped rules, source/compiled-byte correspondence, 80 paths and 1,322 queries; 1,784-byte ELF. Repeat matched the pinned ELF SHA-256 `b3252d2b6701d7f524095b3401e4959f552498e30e8557021e9d5abf87a64ee0`. Receipt and IDL are committed; ELF is regenerated, not committed.

With Lean 4.36.0, run from this directory:

```
lean -DwarningAsError=true -o ElasticUnits.olean ElasticUnits.lean
LEAN_PATH=. leanchecker ElasticUnits
```

Five theorems checked; independent leanchecker replay exit 0. `award_valid`, `retire_valid` depend on propext, Classical.choice and Quot.sound; the remaining three are axiom-free. Model assumptions are explicit. No full program safety claim, real runtime replay, economic validation, original reBase parity or audit.

## Local execution (not Devnet deployment)

With `solders==0.29.0`, run `python replay.py /tmp/elastic-units-build/elastic_units.so` from this directory. Five fictional instructions (initialize, award twice, retire twice) were executed in a fresh in-process LiteSVM, using ephemeral test keys and precreated synthetic account storage. All five states matched the written expected snapshots; two runs produced identical JSON. Observed CU: 63, 79, 79, 91, 91. This does not exercise a real farm, real deposits, or payout. No network traffic or funds.
