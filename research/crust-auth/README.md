# Crust Auth — research foundation

Status: design-only and offline model research; not a production authentication provider.

Crust Auth adapts our existing [Agent Auth](https://github.com/Solizardking/agent-auth/tree/05728ff991e14dfab75528f06473d210bce108b0) reference (MIT), including its CAAP/1.0, SIWS, Better Auth plugin and agent capability concepts. It is inspired by [Blood Oath](https://oath.bloodpkgs.org/), which explicitly disclaims production readiness. No code is imported from either project here.

## Architecture

- Identity and sessions: established OAuth/OIDC and wallet authentication libraries, vendor-reviewed integration; never write new cryptography or credential processing in this preview.
- CAAP/SIWS adapter: optional, separately reviewed verification and read-only attestation. NFT or token holdings are not proof of a GitHub identity, entitlement to payouts or authorization to sign transactions.
- Crust policy: small pure typed predicate models over synthetic facts; distinguish authentication, membership, recorded maintainer approval and resource permission. Prove only the explicitly modeled properties, not the deployed service.
- Existing Clerk-backed web identity stays in place; evaluate interoperability with Agent Auth via a test-only adapter before changing existing sign-in.
- Surface discovery: public read-only documentation and MCP tools; write operations, credential issuance and account connection are out of scope.
- Claims: preserve GitHub-account binding, separate accepted work from payout authorization, no keys or real financial transactions.

## Phases

1. P0 offline capability glossary, fictional actor and resource fixtures, explicit scope boundary, and deterministic evidence format. No live accounts or authentication.
2. P1 review established provider integration with test identities and independent conformance checks; no public deployment until separately approved.
3. P2 map project applications (Studio, Terminal, MCP, bounty portal) to least-privilege capabilities; define independent review and user consent requirements before any production rollout.
4. P3 review authentication/session lifecycle, account deletion/recovery, privacy, audit logs and operational readiness. Adopt [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) security guidance for OAuth flows, and official provider documentation.
5. P4 publish scoped test receipts and an integration guide. Production readiness remains a distinct decision.

No authentication tokens, wallet keys, secrets, or real account records are used or stored in this phase. No service is contacted, connected, deployed, or granted new access.

## Community research

Potential non-funded tasks: documentation parity, local synthetic policy model, independent fixture replay, and usability of the developer onboarding mockup. Any actual bounty needs explicit budget and activation approval; production security research and exploit testing are excluded.

## P0 synthetic policy fixture (implemented)

The three pure fictional community-policy predicates in `policy.crust` were parsed, type-checked and interpreted for all 20 truth-table rows; all matched a Python boolean reference. Two tests passed; two receipts were byte-identical. Run `python3 -B research/crust-auth/test_policy.py` from the repository root. The receipt hash is `ded3ea7ada275ea9ff1c57ef76390f0ca2ab0f6af28233389a395441ab429bf0`. These are educational rules over fictional facts, not access control over actual resources, a formal proof or an auth implementation. The portable design is Solana-first with future separately reviewed provider adapters, not a claim of multichain authentication today.
