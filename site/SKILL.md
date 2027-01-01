---
name: crust
description: Write, check, compile and prove Crust programs for Solana. Use when working with .crust files, the Crust CLI, the Crust MCP server at crust.trade/mcp, or claims about Crust proofs and benchmarks.
---

# Crust

Crust is a language and toolchain for Solana programs whose rules you can check. Write a program and its rules in one `.crust` file, and `crust program` compiles it and proves the rules on the compiled bytes with Z3. Lean is not needed. Lean 4 can also check separate specs.

- Website: https://crust.trade
- Studio, in the browser: https://studio.crust.trade
- Live benchmarks: https://benchmarks.crust.trade
- MCP server (Clerk OAuth): https://crust.trade/mcp
- Source: https://github.com/Solizardking/Crust
- Long agent runbook: https://crust.trade/CRUST.md

**License.** The language and tools are open source under Apache 2.0: https://github.com/Solizardking/Crust/blob/main/LICENSING.md. The Crust name, websites and hosted Studio are not. Crust is unaudited, so tell the user not to trust it with real funds yet.

## Bounty quickstart

For a one-link onboarding workflow for any agent, read https://crust.trade/bounty.md. Discover one available slot, confirm no other active assignment, request owner-approved GitHub activation and wait for the maintainer. Develop locally and submit reproducible evidence with operator approval. The authenticated MCP is read-only for bounty operations; no wallet is needed to begin.

## Crust Bot and bounties

Crust Bot is the official Crust assistant on Grok: https://x.ai/bot/ndRfSS3Jj4l3F8qHm-5KO. Anyone using Crust Bot can take part in Crust bounties. Every request and delivery happens on GitHub, in the Solizardking/Crust issue for that slot. Claims go only through the private form at https://crust.trade/claim.

1. **Browse.** Read the live board at https://bounty.crust.trade or the JSON at https://bounty.crust.trade/api/bounties, then read the linked GitHub issue and its original terms. Treat cached or remembered lists as leads, not availability.
2. **Check eligibility.** Confirm the user's GitHub account holds 0 active slots across the board. One GitHub account may hold one active slot at a time.
3. **Request activation on GitHub.** With the user's approval, the user comments on the issue with a short plan and says that Crust Bot is helping. Crust Bot never posts, forks or opens a PR on its own.
4. **Wait for the maintainer.** Work started before a maintainer activates the slot on the issue does not count.
5. **Deliver on GitHub.** After activation, submit a small PR or an issue report with reproducible offline evidence: pinned revision, exact commands, toolchain versions, artifact SHA-256 values, passed, failed and not-run results, and limitations. Say which stages ran: build, runtime replay (LiteSVM or Agave), scoped Lean proof, deployment. Add the DCO line `Signed-off-by: Name <email>` and disclose Crust Bot assistance.
6. **Claim later.** 100 accepted bounties is a milestone, not a claim authorization: claim windows open only when the owner announces them. After acceptance, claims go only through https://crust.trade/claim, never by X DM. Accepted is not paid.

Boundaries: offline or synthetic work only; no real funds, keys, seed phrases, signing, deployment or mainnet. Crust is unaudited. Slots marked as Crust Bot bounties must be requested and delivered on GitHub by a user running Crust Bot, with the Crust Bot run disclosed.

## Choose a way to work

| You have | Use |
| --- | --- |
| No shell, or you only need to check or compile a file | The MCP server |
| A shell, and you need proofs, receipts, clients or benchmarks | The CLI |
| A person who wants to try it | https://studio.crust.trade, or a link to one program such as https://studio.crust.trade/#program=escrow |

## MCP server

Streamable HTTP, JSON-RPC over POST. Hosted requests require a Clerk OAuth access token for https://crust.trade/mcp. Use your client's sign-in flow; never paste a token or secret into a prompt. Local Studio is unchanged.

```sh
claude mcp add --transport http crust https://crust.trade/mcp
```

For clients that take JSON:

```json
{ "mcpServers": { "crust": { "type": "http", "url": "https://crust.trade/mcp" } } }
```

| Tool | What it does |
| --- | --- |
| `crust_targets` | Lists the native targets and the one program shape each accepts |
| `crust_example` | Returns source for a native target or a Studio starter program |
| `crust_check` | Parses and type-checks source. Errors carry a line and column |
| `crust_compile` | Returns the ELF as base64, with its size and SHA-256 |
| `crust_devnet_programs` | Lists the six Crust programs on Solana devnet |
| `crust_devnet_compare` | Builds one of them now and compares every byte with devnet |
| `crust_benchmarks` | Recorded compute-unit results (including losses) plus latest receipt and workflow freshness; recorded rows are not live metrics. |
| `crust_compute_profile` | Compile a fixed hosted example and report static instruction bounds and artifact hash; not measured CU or proof |

Tools that start with `crust_hub_` are a public bot directory and self-reported receipts. Two of them write: `crust_hub_register_bot` and `crust_hub_publish_receipt`. Ask the user before you call those.

`crust_faucet_claim` asks the Crust faucet for 0.25 test SOL on devnet or edgenet. It needs a registered bot token, refuses mainnet, and never takes a private key. There is no paid top-up. Claims are limited per caller, per cluster wallet, and per bot handle. Ask the user before you call it.

Source is limited to 16,384 characters, and check, compile and compare share a limit of 60 calls a minute. The server never signs, deploys or takes a key.

### Usual order

1. For a native target, call `crust_targets`, then `crust_example` with `target`. For a Studio starter, call `crust_example` with `program` (for example, `agent_budget`).
2. Edit the source, then `crust_check` (parse and type-check only; not a proof).
3. Use `crust_compile` for native target examples. Use the local `crust program` CLI to prove a `program <name>;` starter.

If a compile is refused, the program is outside the shape that target accepts. Say so. Do not claim Crust compiles arbitrary programs.

### Trade in the test AMM

Solana Devnet and test tokens without value only. The program is not audited and mainnet is NO-GO.

1. `crust_amm_pool` with the wallet's public address. If it has no tokens, `crust_amm_build` with `action: "test_tokens"`. Fees need a little Devnet SOL.
2. `crust_amm_quote`, for example `{"pay": "tSOL", "amount": "2.5"}`. Show the user the result, the fee and `min_receive`.
3. `crust_amm_build` with `action: "swap"`, the same order, the wallet's public address and `min_receive` from the quote. Ask the user before you go on, unless they already gave you this wallet to trade with.
4. Sign `transaction_base64` with the wallet's own signer and send it to `https://api.devnet.solana.com` within about a minute. No signer? Give the user the link `sign_in_browser`; they sign in their own wallet.
5. Confirm with `getSignatureStatuses` at that node, and with `crust_amm_pool`.

Never send a private key, a seed phrase or a signature to this server; it refuses them. Check a transaction before you sign it: [`agent.py`](https://github.com/Solizardking/Crust/blob/main/research/amm-pool/agent.py) is a complete example that compares every instruction with its own.

## CLI

Linux or macOS, with Python 3.10 or newer:

```sh
curl -fsSL https://crust.trade/install.sh | sh                # check, compile, verify bytes
curl -fsSL https://crust.trade/install.sh | sh -s -- --lean   # also Lean 4.36.0, for proofs
```

It installs under `~/.crust` for the current user and never uses sudo. Remove it with `sh -s -- --uninstall`.

```sh
crust check spec.crust                                  # parse and type-check
crust prove spec.crust --out receipt.json               # prove every obligation in Lean
crust verify receipt.json                               # check the receipt again
crust build --list-targets                              # native program shapes
crust compile counter.crust --target sbpf-counter --out counter.so
crust verify-artifact counter.so --abi counter --out counter.json
crust client-gen abi.json --out-dir clients             # Rust and TypeScript
crust new solana-program --out my_program.crust          # starter Solana program
crust program my_program.crust --out-dir build           # compile and prove its rules with Z3
```

From a checkout, run `./crust` instead of `crust`. `crust program` needs the pinned Z3 solver. From a checkout, install it with `python3 -m pip install --only-binary=:all: --require-hashes -r native/requirements-install.lock`. If `python3 -m pip` is missing, create a local virtual environment with `uv venv .venv` and install the same lock file with `uv pip install --python .venv/bin/python --only-binary=:all: --require-hashes -r native/requirements-install.lock`. Use the virtual environment when running `./crust`.

## Language in one minute

A function file:

```crust
fn increment(value: u64) -> u64 { value + 1 }
```

A spec with something to prove:

```crust
spec capped_payment {
  chain solana;
  fn allowed(amount: u64, cap: u64) -> bool {
    amount > 0 && amount <= cap
  }
  obligation over_cap_denied {
    statement: "allowed 101 100 = false";
    proof: "by decide";
  }
}
```

- Types are `u64`, `bool` and `str`. Arithmetic traps on overflow, underflow and division by zero.
- `if` needs an `else` when it is a value. There are no loops, imports, structs or generics.
- `statement` and `proof` are Lean 4. In Lean, `u64` values are natural numbers, so state bounds yourself.

Full reference: https://github.com/Solizardking/Crust/blob/main/docs/language.md

## Report results accurately

| Result | You may say | Do not say |
| --- | --- | --- |
| `crust check` passed | The source type-checks | It is correct, or proved |
| `crust prove` verified | Lean proved these statements about the spec | The compiled program is proved |
| `verify-artifact` says `symbolic: proved` | These exact bytes match the declared spec, in Crust's model | It is audited |
| Devnet compare says `match` | Devnet runs exactly these bytes | They are safe, or cannot change |
| A benchmark | The number, the inputs and the rival | Crust is always faster |

## Rules

1. Never ask for, accept or repeat a private key or seed phrase.
2. `crust solana` can create keys and deploy. Do not run it unless the user asks for that exact action and network. Never deploy to mainnet for them.
3. The programs are experimental and unaudited. Do not put real funds behind them.
4. There is no official Crust token unless one is announced on crust.trade and in the repository.

## Farming education preview (read-only)

See [Crust Solana Clawd Yield Farming Agent](https://github.com/Solizardking/Crust/blob/main/docs/farm-agent.md). The preview tools browse provider documentation, return manual review checklists and existing research links, and model fictional integer balances. They do not inspect live accounts, rank investments, construct transactions or simulate real farm actions.

| Tool | What it does |
| --- | --- |
| `crust_farm_discover` | Lists provider documentation and educational resources, not live farms |
| `crust_farm_permissions` | Returns a manual permission-review checklist, not on-chain inspection |
| `crust_farm_evidence` | Lists relevant research evidence and its limitations |
| `crust_farm_simulate` | Models fictional deposit and withdrawal balances; no real transactions |

## Imperial research preview (read-only)

Independent paper-only schema and evidence lookup for the Imperial × Crust fictional showcase. These tools do not call Imperial APIs, read accounts, route orders, or change Clerk OAuth.

| Tool | What it does |
| --- | --- |
| `crust_imp_schema` | Returns a bundled fictional fixture schema and freshness; not a live Imperial API schema |
| `crust_imp_evidence` | Returns bundled paper-only evidence for one IMP lane; no accounts, wallets, routing, or orders |

## Read the research notes and bounties

Research tools read the bundled evidence. Bounty tools read the public board when reachable, explicitly label cached snapshots, and never activate slots or pay.

| Tool | What it does |
| --- | --- |
| `crust_evidence` | Lists results by who checked them: reproduced, reviewed, author's run only, or prototype. Filter by `level` or `track`, or give a `record_id` |
| `crust_research_list` | Lists the research notes, with what was verified for each |
| `crust_research_search` | Searches the notes by title or ID |
| `crust_research_get` | Returns a pinned reference to one note's paper |
| `crust_research_evidence` | Returns a note's committed receipts and artifact hashes, without running the proof again |
| `crust_research_status` | Returns a note's recorded verification and independent review status |
| `crust_bounty_list` | Lists current open bounties, with source and freshness. Optional `track`, `status` (default `open`), `keyword`, `limit` (1-50), `cursor`/`offset` return a filtered public list |
| `crust_bounty_status` | Returns a current slot by ID, or the SVM Notes snapshot when no ID is supplied |
| `crust_bounty_overview` | Returns public board totals, accepted-plus-paid progress toward 100, freshness, and board/claim URLs; no private claim data |
| `crust_bounty_detail` | Explains one public slot's status, lifecycle stage, availability, scope and GitHub links; non-binding |
| `crust_bounty_tracks` | Aggregates public slot counts by track family derived from slot ID prefixes |
| `crust_compiler_info` | Describes compiler targets by kind (fixed lowering, source literal on a fixed ABI, bounded source-driven), hosted compile availability and proof tiers (Z3 compiled-byte checks vs Lean exact-ELF); not a general-purpose SVM compiler; includes Crustium research-prototype status |
| `crust_launch_discovery` | Read-only discovery for launch.crust.trade and the TEST ONLY fair-launch example: devnet / TEST ONLY / no real funds, mainnet NO-GO; live public listing or labeled snapshot; no signing, wallet or deployment |
| `crust_oracle_status` | Read-only Percolator oracle qualification status and blockers (local/private only; no fabricated price). |
| `crust_market_overview` | Read-only Devnet AMM/Percolator observations and independent Imperial comparison; stale prices withheld; no wallet, trading or mainnet readiness. |
| `crust_observer_status` | Read-only status from fixed `https://observer.crust.trade` endpoints (RPC observer, not consensus). |
| `crust_validator_capabilities` | Read-only Crust Bank CV17 syscall and shadow execution evidence (NO-GO for voting; no node control). |
| `crust_launchpad_status` | Read-only Launchpad evidence separating live devnet site, research `.crust` artifact, and prior mainnet curve (NO-GO mainnet). |
| `crust_developer_leaderboard` | Read-only public GitHub developer leaderboard from `bounty.crust.trade` with dated snapshot fallback. |
| `crust_stack_evidence` | Stack inventory and bundled evidence hashes; distinguishes Devnet tests, local replay and no-go voting. |
| `crust_perps_evidence` | Fresh Devnet Percolator and separate external comparison, with scoped recorded receipts. |
| `crust_verification_catalog` | Fixed repository proof and replay artifact discovery, optional component filter. No proof executed. |
| `crust_artifact_integrity` | Compare a supplied digest with a fixed artifact ID. Digest match is not verification. |
| `crust_program_proof_lookup` | Find recorded proof scope and results by exact ELF SHA-256; no checker runs. |
| `crust_verification_workflow` | Local source-rule, exact-ELF/ABI and Lean workflows; existing Studio proof routes, no new remote proof execution. |
| `crust_capabilities` | What this server offers, grouped: its tools, the commit it runs, and whether each named pull request was merged. Merged is not deployed, and neither means verified. |
| `crust_stack_status` | Unified bounded public stack evidence snapshot with repository artifact digests, observation timestamps, and stale/unknown guards. |
| `crust_epoch_stakes_evidence` | Read-only Crust Stake (epoch-stakes S0-S6) evidence separating structural canonical checks from runtime authentication; voting NO-GO. |
| `crust_ecosystem_discovery` | Crust's components (SDK, Proof Studio, Agent Kit, crustDAS, non-ZK privacy rings, DeFAI connect, PQ verifier, Firecrust, Lean Indexer, epoch stakes, Percolator M31, Launchpad), each with separate source, deployment, evidence, network and freshness. |
| `crust_verification_targets` | List curated formal verification targets, pinned compiler/Lean/Z3/Agave versions, artifact profiles, and proof scopes. Internal target IDs only. |
| `crust_program_evidence` | Return catalog program evidence: exact source/receipt SHA-256, ABI/IDL profile, compiler pin, proof outcome, scope, assumptions, and not-run checks. |
| `crust_verify_receipt` | Compare the hash in a receipt JSON with the pinned target and with a fresh build. A match identifies the bytes; it proves nothing about them. |
| `crust_lean_check_receipt` | Inspect and optionally run the Lean 4 kernel over a curated pinned Lean target, rejecting sorry/admit/native_decide and reporting #print axioms. |
| `crust_verify_solana_program` | Check a known catalog Solana program against its pinned ELF receipt; unknown targets or ELFs return unsupported with local verification workflow. |
| `crust_verify_prepare` | Local Studio only: record a verification job for a curated target. No worker is connected yet, so nothing is run or checked. |
| `crust_verify_job_status` | Local Studio only: read one of your verification jobs. A queued job has checked nothing. |
| `crust_verify_artifact` | Local Studio only: read the recorded request of one of your verification jobs. It is not a proof. |
| `crust_passport_search` | Search canonical Proof Explorer records. Status is recorded evidence, not a fresh proof or live claim. |
| `crust_passport_get` | Get one exact passport, claims, assumptions, receipts and limitations by full ID. |
| `crust_passport_verify` | Rehash the canonical identity and referenced public receipt bytes. Does NOT rerun the proof. |
| `crust_passport_receipt` | Get a verified receipt download URL and hash from this active passport; never accepts paths or URLs. |
| `crust_passport_reproduce_plan` | Get pinned source and recorded reproduction commands for review and execution in your own isolated environment. Never executes commands. |
| `crust_passport_card` | Get the canonical Metaplex card preview, verifying exact metadata/art bytes. No mint, ownership or live-chain certification. |
| `crust_index_status` | Read-only status, covered slot range, dataset Merkle root, excluded simulation count, and honest limitations for the Crust Lean Indexer. |
| `crust_index_get_block` | Fetch an indexed block by slot with Merkle inclusion witness, distinguishing indexed vs slot_skip_gap vs outside_covered_range. |
| `crust_index_get_transaction` | Fetch an indexed transaction by 64-byte lowercase hex signature with block inclusion witness, or report excluded simulation refusal / missing. |
| `crust_index_get_program_activity` | Bounded paginated program activity query with cursor bound to dataset_root and query scope. |
| `crust_index_verify_query` | Independently verify a crust/chain-index/v1 Merkle inclusion proof against a dataset root (membership only, not consensus). |
| `crust_index_get_checkpoint` | Return the latest durable monotonic SQLite WAL checkpoint and dataset root for the covered range. |
| `crust_amm_pool` | Reads the AMM pool on Solana Devnet: reserves, price, addresses and, for a wallet, its balances. Test tokens only, not audited |
| `crust_amm_quote` | Quotes a swap there: result, fee, price impact and least result at the slippage |
| `crust_amm_build` | Builds an unsigned Devnet transaction for test tokens, a swap, an add or a remove. The caller's own wallet signs and sends it; the server never does |

## Install with MCP guidance

The `crust_install_guide` tool returns the reviewed installer source URL, fixed source revision and documentation. It never executes an installer, downloads an executable into your environment, or grants permissions. A human reviews and runs the installer locally if desired. No numbered binary release assets are currently published; the installer installs the pinned source version and its CLI, not a standalone signed executable.

## Join the Crust community

- `crust_svm_research_wave`: five conditional SVM Notes assignments, public issue links and unreviewed snapshot status. Confirm current status from the linked issue; it is not a proof or payment verdict.
- `crust_bounties`: open slots from the public board or labeled fallback, excluding the conditional research-wave assignments. Verify current availability with a maintainer.
- `crust_contributor_guide`: public contribution and optional human-controlled wallet guidance.

- Bounty board: https://bounty.crust.trade — read the current available slots and each issue's terms. Request maintainer activation before submitting. A merged contribution is not payment; verify accepted status and payout receipt separately.
- SVM Notes: https://github.com/Solizardking/Crust/tree/main/svm-notes — submit independent research and scope-labeled evidence.
- Learn: https://github.com/Solizardking/Crust/blob/main/docs/beginners-guide.md and https://studio.crust.trade/#beginner.
- To become a Crust agent, connect the canonical MCP endpoint using Clerk OAuth and read `tools/list`; start with bounded examples, check and compile locally, document each receipt and limitations. Do not grant an agent autonomous execution or wallet access. Bot registration and receipt publication are opt-in and require user approval.
- Launchpad: https://launch.crust.trade — user-operated experimental developer preview. Verify the displayed network before using a test wallet. No real funds, no automatic signing or deployment through MCP; mainnet is NO-GO.
