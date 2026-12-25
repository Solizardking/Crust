# Crust Metaplex Agents — community research proposal

Experimental, design-only. This is independent research, not an official Metaplex or Solana partnership or a production agent implementation.

Primary references:
- [Metaplex 014 agent registration](https://www.metaplex.com/docs/agents/register-agent): identity records linked to MPL Core assets; public discovery metadata and lifecycle hooks.
- [Metaplex Agent Registry overview](https://www.metaplex.com/docs/smart-contracts/mpl-agent).
- [Existing Lean Solana Client Metaplex models](https://github.com/Solizardking/lean-solana-client/tree/01de75c4e38da754983e1436c971552eda28b238).
- [Crust Auth research](https://github.com/Solizardking/Crust/pull/580); [Agent Auth reference](https://github.com/Solizardking/agent-auth/tree/05728ff991e14dfab75528f06473d210bce108b0).

Start with public metadata standards and local inert records, not an autonomous wallet, delegated execution or an actual Solana agent registration. The identity, authentication, claimed capabilities and evidence of correct execution are distinct. An identity record does not in itself grant access or attest the correctness of a program.

## Proposed first bounty cohort (not funded or activated)

| Slot | Scope | Deliverable | Proposed reward |
|---|---|---|---:|
| MPL-01 | Registration metadata schema | Offline educational native Crust representation of selected inert registration fields and a documented cross-reference to ERC-8004-style metadata. | 0.25 SOL |
| MPL-02 | Inert agent directory fixtures | Deterministic local mock directory with known identities and service descriptions; compare the same fixtures across independent implementations. No actual registration. | 0.25 SOL |
| MPL-03 | Lifecycle teaching model | A small fictional state model of discoverability and metadata updates; distinguish registration concepts from real ownership or execution permissions. | 0.25 SOL |
| MPL-04 | Cross-language evidence | Independently replay the scoped existing Lean teaching-model fixtures and native Crust equivalents; identify gaps rather than assert equivalence. | 0.25 SOL |
| MPL-05 | Developer onboarding | Five-minute offline tutorial for creating a fictional agent profile and reading local evidence; no keys or network. | 0.25 SOL |

Total proposed: 5 slots, 1.25 SOL. Owner approval required before funding and issue creation. No contributor may start paid work until maintainer activation, and only one active slot per GitHub account across the ecosystem.

All work must be local, synthetic, reproducible, pinned, attributed, reviewed and explicit about limitations. No signing, broadcasting, real wallets or funds, on-chain changes, execution delegation, account linking, credential processing, network probing, or exploit work.
