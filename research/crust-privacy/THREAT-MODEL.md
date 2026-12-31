# Crust Privacy Rings — Threat Model & Upstream Reference Analysis (R0)

> **Independence notice:** Helius Solana Privacy Rings repositories are studied strictly as **pinned external references**. No Helius code is copied, no Helius RPC/API is called, and no Helius example proving keys or example program IDs are used.

## 1. Upstream Reference Reconciliation (Pinned 2026-12-31)

| Repository | Pinned Commit | License | Role & Key Observations |
| --- | --- | --- | --- |
| `helius-labs/privacy-rings` (Zolana / TSPP) | `718cdda468f89066dcb30ae2fc1051f7fb584961` | Apache-2.0 | UTXO-based shielded pool (`shielded-pool` / SPP), Photon indexer, Go Groth16 prover (`gnark 0.16.3`, `gnark-crypto 0.21.0`), Forester nullifier queue processor, optional relayer and merge service. |
| `helius-labs/custom-privacy-rings` | `e4ec7af58c9ddd3b296f254380f56d2cf8c0e2f0` | Apache-2.0 | Custom compliance rings (`programs/custom-ring`, `programs/storage`) enforcing auditor encryption and pinned `RuleTable.hash` policy sources inside 24 custom-ring Groth16 circuits; CPIs into SPP via `ring_auth` PDA. |
| `helius-labs/privacy-ring-examples` | `ef8115409ed115cb2f76b2ede4c11f05913dc071` | None declared (**UNAUDITED**) | **Explicitly NOT FOR PRODUCTION.** Swap/escrow examples use insecure deterministic test proving keys from a fixed public seed (anyone can forge proofs) and example program IDs. **Forbidden for any real or production use.** |

### Upstream Trust & Audit Limits Observed
- **Upgrade authority:** In `custom-privacy-rings`, the ring upgrade authority can replace ring program checks until operators freeze the binary.
- **Auditor visibility:** The ring auditor decrypts all ring UTXOs and can link enrolled spends across rings (cannot spend without a delegate role). `auditor_pubkey` is fixed at `Initialize`.
- **Circuit/key rotation:** Any circuit upgrade requires rotating proving keys, embedded Rust verifying keys, checksums, and circuit fingerprints together.
- **Hosted vs self-hosted:** Example devnet/mainnet flows route RPC, Photon indexer, and attested TEE prover through a single Helius endpoint (`/v1/spr`). Crust targets **self-hosted indexing and local verification** to avoid trusting a single hosted RPC/prover operator.

---

## 2. Default Confidential Ring vs Custom Policy Ring Comparison

Grounded in `helius-labs/privacy-rings/docs/spec.md` (`718cdda4`) and `helius-labs/custom-privacy-rings/README.md` (`e4ec7af5`):

| Dimension | Default Confidential Ring (SPP Direct) | Custom Policy Ring (Ring Program -> CPI SPP) |
| --- | --- | --- |
| **Sender identity** | **Public** (Ed25519 signer visible on-chain). | **Private** in anonymous mode when submitted via a relayer (relayer is public; hidden Ed25519 sender private on-chain). |
| **Recipient identity** | **Public** (each output UTXO is prefixed with owner pubkey for fast Photon sync without trial decryption). | **Private** on-chain in anonymous mode (request-tagged / ring-encrypted); visible to Ring RPC / auditor. |
| **Asset (mint)** | **Private** inside shielded transfers; **Public** on deposit and withdrawal. | **Private** inside shielded transfers; **Public** on deposit and withdrawal. |
| **Amount** | **Private** inside shielded transfers; **Public** on deposit and withdrawal. | **Private** inside shielded transfers; **Public** on deposit and withdrawal. |
| **Shielded balances** | **Private** (UTXO commitments + nullifiers); owner decrypts locally with viewing key. | **Private** on-chain; **decrypted by Ring RPC / auditor** holding auditor keys. |
| **Transaction fees** | **Public** (paid by user's Ed25519 fee payer or optional relayer). | **Public** (paid by Ed25519 sender or relayer). |
| **Off-chain requests** | Client queries Photon indexer by owner pubkey tag (`getEncryptedUtxosByTags`) and optionally calls remote prover. | Client authenticates to Ring RPC (`get_decrypted_utxos_by_owner`, co-signing, enrollment, managed merges). |
| **Authorized audit access** | Opt-in via user's Transaction Viewing Key / ViewingKey. | **Mandatory** auditor encryption proved inside the Groth16 ring circuit; optional freeze authority, co-signer, permanent delegate. |
| **Sender ↔ recipient linkability** | **Linkable** (both pubkeys public on shielded transfer). | **Unlinkable on-chain** in anonymous policy-ring transfer (linkable by auditor / Ring RPC). |

---

## 3. Request Metadata Leakage & Data Retention Model

Even when amounts and assets are encrypted on-chain, **off-chain request metadata** leaks private information unless explicitly modeled and bounded:

| Leakage Vector | Threat | Crust Mitigation in R0–R3 (and Future Gates) |
| --- | --- | --- |
| **Indexer / RPC query correlation** | Querying a hosted indexer by owner pubkey or asset ID links IP address, timing, and wallet graph. | Self-hosted local `crustDAS` replay; zero hosted Helius/RPC calls. |
| **Owner pubkey & view-tag tagging** | Public owner-pubkey prefixes on UTXOs allow observers to track wallet activity frequency and UTXO fragmentation. | Documented explicitly as a non-anonymity property; no anonymity claimed. |
| **Timing, size & deposit/withdrawal correlation** | Matching deposit and withdrawal amounts/timestamps de-anonymizes shielded pools. | Out of scope for R0–R3; explicitly listed as non-goal (`anonymity_guarantees`). |
| **Agent prompt & tool-output leakage** | Passing private witnesses, balances, or viewing keys into LLM prompts or tool outputs leaks them to model providers and logs. | Local private plane isolation; `SECRET_FIELD_DENYLIST` enforced on all receipts, tool outputs, and logs; negative-control tests verify zero leakage. |
| **Log & cache retention** | Debug logs, SQLite journals, or HTTP caches retaining raw witnesses or full holdings. | Receipts store only public digests and minimal claims; SQLite journal stores only policy/nonce/budget state, never private witnesses. |
| **Prompt injection via untrusted metadata** | Malicious token metadata, memos, or `purpose`/`audience` fields attempting to override agent policy or exfiltrate secrets. | Deterministic policy engine outside the LLM; strict schema validation, control-character/injection rejection, and mandatory owner approval preview. |

---

## 4. Architectural Decision (R0)

**Decision:** Design an **independent Crust research abstraction** (`crust/privacy-receipt/v1`, `crust/privacy-statement/v1`, `crust/privacy-policy/v1`) rather than copying upstream Zolana/Helius code or claiming wire compatibility prematurely.

**Rationale:**
1. Zero license/code-copy risk and zero dependency on unaudited example proving keys or hosted endpoints.
2. Directly composes with `crustDAS` (`TrustedCheckpointPolicy`, `getCrustAssetEvidence`, completeness semantics) and `research/agent-kit` (strict schemas, SQLite WAL journal, deterministic refusal).
3. Allows formal Lean 4.36.0 verification of admission, replay, conservation, policy isolation, and minimum-disclosure boundaries **before** plugging in a reviewed cryptographic proof backend in R4/R6.
