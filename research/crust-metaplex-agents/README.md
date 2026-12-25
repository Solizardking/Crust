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

## Phase II — performance, evidence and sustainable agent commerce

Proposed, not implemented. The initial cohort remains unchanged; no extra paid slots are committed.

### 1. Compact metadata and receipts

Keep the canonical MPL Core identity and public EIP-8004 document compatible with the upstream registry. Explore deterministic canonical serialization, compact local representations and content-addressed evidence manifests. Evaluate optional compressed receipt collections separately; Bubblegum assets are not interchangeable with MPL Core agent identities. Compare bytes on disk, encoded bytes, decoding CPU, peak memory and p50/p95 latency on identical pinned offline fixture sets at 100, 1,000 and 10,000 fictional records. Measure both successful and refused malformed local inputs; do not extrapolate these results to on-chain rent or CU without separate evidence. Public reference: [DAS](https://www.metaplex.com/docs/dev-tools/das-api), [Bubblegum V2](https://www.metaplex.com/docs/smart-contracts/bubblegum-v2), [Read Agent Data](https://www.metaplex.com/docs/agents/read-agent-data).

### 2. Proof-carrying service evidence

Start with non-financial, pure, bounded Crust functions such as receipt field counts and deterministic integer quote calculations. State every property and input domain, pin compiler and artifact hashes, independently replay against a simple reference, and retain negative controls. Distinguish source/model checks, compiled-byte checks, execution receipts and independent reproduction. A proof receipt describes only the checked function and assumptions; it does not authenticate an agent or guarantee correct inference, authorization, service delivery or the underlying registry. Publish the evidence format for upstream review and make it discoverable through a proposed read-only research MCP catalog.

### 3. Service economics and privacy

Metaplex documents [agent commerce](https://www.metaplex.com/docs/agents/agent-commerce) and [x402](https://www.metaplex.com/docs/agents/x402), with USDC-based service payments. Research a mock, offline paid-API accounting example: fixed-price proof/benchmark jobs, simulated costs, transparent fee allocation, and unit economics (revenue less compute, RPC and service costs). Compare pricing models with fictional data; do not promise profit. Privacy means protecting customer prompts, documents and identifying metadata through minimization, encrypted transport/storage and restricted access; ordinary public-chain payment records are not anonymous. No private key or payment credential enters proof receipts or observability. Future interoperability should use reviewed upstream integrations rather than invent a private payment protocol. No actual payment requests, signing, settlement or autonomous purchases in this phase.

### 4. Optional curve research

Keep service earnings separate from token speculation. The existing [Crust launchpad research](https://crust.trade/launchpad.html) is an experimental, unaudited developer preview, not a source of guaranteed liquidity. Compare a fictional, closed-loop curve model against direct service revenue on synthetic inputs; publish reserve accounting, fee-rounding, capital-at-risk assumptions and explicit limitations. Do not mint or list a token, link a real asset, deploy a curve, construct transactions, or transfer funds. The newer [Metaplex agent finance reference](https://www.metaplex.com/docs/agents/agent-finance) says its agent-token creation service is retired; ask maintainers whether any independent interoperability research is appropriate rather than assuming compatibility. A liquidity facility requires separate economic, legal, security and independent technical review before any real-money proposal.

### 5. Upstream collaboration

Offer Metaplex a small stand-alone, dependency-light evidence example: a fictional registration metadata fixture, compact serialization comparison and scoped Crust receipt for one pure mathematical function. Include pinned versions, licenses, reproducible commands, timing methodology and honest limitations. Ask maintainers whether a documentation example or test fixture would be welcome before proposing an upstream integration. No official partnership implied.

## Revelation / RAT-1 reference (proposed follow-on)

The public [Revelation documentation](https://revelation.lean.trading/) reports a deployed RAT-1 curve upgrade on 2026-12-17 and 28/28 scoped Lean 4.34.0 theorems. It separately identifies independent security review as outstanding and distinguishes a superseded evidence-bundle ELF from its reported deployed artifact. These are publisher-reported facts, not new independent verification performed here.

Use historical Revelation artifacts and the separately maintained Crust launchpad as reference inputs only. First identify the exact source revisions, licenses, proof statements, compiler revisions, and receipt-to-artifact relationships in each evidence bundle. Catalogue overlaps and gaps without treating a theorem count as a deployed-program audit.

Study a fictional agent-service economy offline: explicit cost and revenue accounts, optional synthetic curve funding, consistent fee arithmetic, transparent reserve accounting and testable assumptions; compare against a simple direct-payments-only service model. A future native Crust implementation should initially cover only pure mathematical functions on synthetic values. Require scoped proof receipts, independent reproduction, and like-for-like performance measurements. Do not claim that agent identity, service quality, revenues, liquidity, returns, or external contracts have been verified.

For a first contribution upstream, ask whether Metaplex welcomes a small educational evidence/metadata fixture; provide benchmarks and limitations, not a token-launch proposal requiring production integration. Their current [agent-finance documentation](https://www.metaplex.com/docs/agents/agent-finance) notes retirement of the native agent-token creation service; no assumption is made about support for external curve tokens or revival of that service. No new bounty funding, wallet operations, launches, on-chain interaction, signing, spending, or deployments under this follow-on.
