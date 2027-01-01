# M1: Crust ledger + native Stake lifecycle

References: [Stake fork](https://github.com/Solizardking/stake/tree/2ad0a955a4e670fc287f32f735b6319cc09f2176), [Marinade Anchor implementation fork](https://github.com/Solizardking/liquid-staking-program/tree/ee498aa559e9def323ea87d8f84c2e7a3b5ccca2) (architectural inspiration, not a port or production compatibility claim). No upstream source copied. This is a single-owner, zero-reward educational integration, not a liquid staking protocol.

In an isolated Solders LiteSVM 0.29.0 process, use the runtime's installed Stake and Vote programs to initialize, delegate, deactivate, and withdraw. Each of the four lifecycle transactions also invokes a compiled Crust ledger as another instruction in the same local transaction, with a separate vote initialization transaction. All five succeed, principal stays constant until withdrawal, shares are zero at final redemption, and two complete replays produce identical receipt JSON. Clock epochs are set in the fixture, not real network warmup/cooldown, and no inflation rewards are simulated. Deterministic fixture keys must NEVER be used outside the local VM.

Crust proof: 19/19 scoped rules and byte/source correspondence (107 paths, 1770 queries), 2088-byte ELF. Two rebuilds matched ELF/IDL and proof fields excluding elapsed time. Five independent Lean model theorems checked with Lean 4.36.0, no sorryAx; these do not prove the Stake Program or ledger correspondence. Ledger is not an SPL token and does not authenticate the relationship between its state and real stake accounts beyond the coordinating local harness. No production deployment, no network, no real funds, no CPI-based custody, no real exchange rate.

From the pinned compiler checkout (compiler fingerprint in proof.json; Crust 0.1.0, Z3 5.5.0, Solders 0.29.0):
```sh
python3 crust program research/defai/promise-stake/lifecycle/lifecycle.crust --out-dir /tmp/crust-stake-m1
python3 research/defai/promise-stake/lifecycle/replay.py /tmp/crust-stake-m1 > /tmp/crust-stake-m1.json
cmp /tmp/crust-stake-m1.json research/defai/promise-stake/lifecycle/receipt.json
lean research/defai/promise-stake/lifecycle/Lifecycle.lean
```

Next independent gates: multi-owner fictional share accounting, explicit rounding and reserve-vs-share obligations, native stake observation and epoch-history validation, and matched Anchor-vs-Crust reference fixtures. No production program replacement claim until independent runtime and proof review, full stake semantics and custody design review. No bounty changes.
