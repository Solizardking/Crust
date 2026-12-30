# Crust Agent Kit — M0 (research preview)

A Solana-oriented agent harness for developers to create their own policy-bound agents, prepare .crust programs and eventually execute approved actions with verifiable evidence. Inspired by [Solana Clawd](https://github.com/x402agent/solana-clawd)'s sense → think → prove → authorize → execute → attest lifecycle and [Anton](https://github.com/Solizardking/Anton)'s spec/approval/proof/kernel-check separation. These are architectural references; no upstream runtime code was copied. No claim of being the first in the world has been established.

## Reproduce M0

From the repository root with the pinned native requirements installed:

```sh
PYTHONPATH=.:sdk/python python research/agent-kit/harness.py --name my-agent --limit 100
PYTHONPATH=.:sdk/python:research/agent-kit python -m unittest discover -s research/agent-kit -v
PYTHONPATH=.:sdk/python python research/agent-kit/prepare.py research/agent-kit/constitution.crust /tmp/my-agent-preview
lean research/agent-kit/Constitution.lean
```

The harness creates an isolated local agent, checks typed requests using the compiled constitution, and exposes two in-process MCP-shaped fixture tools. Only the owner-invoked `prepare.py` command builds/proves a supplied local program and exports ELF, IDL, proof report and an unsigned Devnet-targeted preparation manifest. It does not create a transaction or make deployment approval claims. Use a new output directory. `Constitution.lean` is a candidate abstract model with six theorem statements, not a proof of the compiler or entire harness; **Lean 4.36.0 execution NOT RUN** on the M0 authoring host.

## Evidence

Pinned base: `75b48f1bdc0178e2cd26f78b79027fdba2247ceb`. Z3 5.5.0, Solders 0.29.0. Compiled constitution: 1,552 bytes; 10/10 scoped rules proved, 68 paths, 1,122 queries. Runtime fixture admissions/refusals and unchanged rejection states tested with LocalVm (synthetic signers, cryptographic signature verification disabled). Five test methods passed, including malformed requests, direct bad signer/tool, duplicate nonce, budget limits, socket prohibition and unsigned preparation artifact hashes. Two independent fresh demo sessions produced byte-identical unsigned receipt streams. `demo.jsonl` is the deterministic local fixture, not a signed attestation or a chain record. `evidence.json` is a compact report; no full repository suite or independent audit claimed.

## Next gates

- M1: Lean 4.36.0 kernel check and axiom inventory, approved theorem statements, exact source/ELF refinement join. Anton bundle interface uses explicit owner approval for submission; no external keys or uploads in M0.
- M2: authenticated MCP protocol transport, strict tool schemas, immutable capabilities and invocation limits, authority bound to authenticated identities, trusted runtime clocks, expiry and replay protection across restarts. Persistent atomic admission journal; pin tool implementation hashes, receipts, and agent/owner policy IDs. No caller-supplied identities or clocks.
- M3: read-only finance/blockchain tools (Observer, Percolator, validator/Lean client, AMM); verify source authenticity, freshness, chain identity and receipt boundaries. `unknown` or unavailable evidence fails closed.
- M4: Studio program authoring and agent creator; build/prove/simulate, exact artifact digest challenge, owner-reviewed Devnet deployment plan, explicit owner-controlled signing and transaction readback. No model access to key material. Add x402 payment previews only; require separate explicit owner approval before any live external calls or payments.
- M5: adversarial concurrency/tamper tests, independent Linux/Mac reproduction, external review and staged release. Mainnet and real funds remain out of scope until separately authorized and reviewed.

Constitution = executable admission policy, not a prompt. Receipt hashes establish integrity only when checked against trusted evidence; they are not authentication. Local in-process objects are trusted host-side state; a caller with arbitrary Python access can bypass them. No externally exposed server, persistent state, real signers, provider keys, transactions or funds. The demo tools are fictional integer calculations, not trading signals.
