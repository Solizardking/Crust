# Connect to Crust from any compatible MCP client

- Endpoint: https://crust.trade/mcp (Streamable HTTP; Clerk OAuth required on the hosted endpoint).
- Portable plugin files: `plugins/crust/plugin.json` and `plugins/crust/mcp.json`. Clients supporting these manifests may import the package. Other clients can add the URL directly. Client compatibility and installation must be verified per host.
- Tools: use `tools/list` to discover currently available language and evidence tools. The plugin advertises exactly the tools the server registers; the list below is kept in sync with the server registry by the CI parity gate (`tools/mcp_plugin_sync.py`).

  | Tool | What it does |
  | --- | --- |
  | `crust_targets` | Lists the native targets and the one program shape each accepts |
  | `crust_example` | Returns the example source for a target |
  | `crust_check` | Parses and type-checks source. Errors carry a line and column |
  | `crust_compile` | Returns the ELF as base64, with its size and SHA-256 |
  | `crust_devnet_programs` | Lists the six Crust programs on Solana devnet |
  | `crust_devnet_compare` | Builds one of them now and compares every byte with devnet |
  | `crust_benchmarks` | Returns recorded compute-unit results, including the ones Crust loses |
  | `crust_compute_profile` | Compile a fixed hosted example and report static instruction bounds and artifact hash; not measured CU or proof |
  | `crust_farm_discover` | Lists provider documentation and educational resources, not live farms |
  | `crust_farm_permissions` | Returns a manual permission-review checklist, not on-chain inspection |
  | `crust_farm_evidence` | Lists relevant research evidence and its limitations |
  | `crust_farm_simulate` | Models fictional deposit and withdrawal balances; no real transactions |
  | `crust_imp_schema` | Returns a bundled fictional Imperial-research fixture schema and freshness; not a live Imperial API |
  | `crust_imp_evidence` | Returns bundled paper-only IMP lane evidence; no accounts, wallets, routing, or orders |
  | `crust_evidence` | Lists results by who checked them: reproduced, reviewed, author's run only, or prototype |
  | `crust_research_list` | Lists the research notes, with what was verified for each |
  | `crust_research_search` | Searches the notes by title or ID |
  | `crust_research_get` | Returns a pinned reference to one note's paper |
  | `crust_research_evidence` | Returns a note's committed receipts and artifact hashes, without running the proof again |
  | `crust_research_status` | Returns a note's recorded verification and independent review status |
  | `crust_bounty_list` | Lists current open bounties, with source and freshness; optional track/status/keyword/limit/cursor filters |
  | `crust_bounty_status` | Returns a slot by ID, or the SVM Notes snapshot without an ID |
  | `crust_bounty_overview` | Returns public board totals, accepted-plus-paid progress toward 100, freshness and board/claim URLs |
  | `crust_bounty_detail` | Explains one public slot's status, stage, availability, scope and GitHub links; non-binding |
  | `crust_bounty_tracks` | Aggregates public slot counts by track family derived from slot ID prefixes |
  | `crust_compiler_info` | Describes compiler targets by kind, hosted compile availability and proof tiers; not a general-purpose SVM compiler; includes Crustium research-prototype status |
  | `crust_launch_discovery` | Read-only launch.crust.trade and TEST ONLY fair-launch discovery: devnet / TEST ONLY / no real funds, mainnet NO-GO; no signing, wallet or deployment |
  | `crust_market_overview` | Read-only Devnet AMM and Percolator observations plus external Imperial comparison. |
  | `crust_oracle_status` | Read-only Percolator oracle qualification status and blockers (local/private only; no fabricated price). |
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
  | `crust_verify_prepare` | Local Studio only: record a verification job for a curated target. It runs only where the owner started Studio with --verify-worker; until then nothing is checked. |
  | `crust_verify_job_status` | Local Studio only: read one of your verification jobs. A queued job has checked nothing. |
  | `crust_verify_artifact` | Local Studio only: read the recorded request or the run manifest of one of your verification jobs. Neither is a proof by itself. |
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
  | `crust_svm_research_wave` | Lists the five conditional SVM Notes assignments and public evidence links |
  | `crust_bounties` | Lists current open slots or labeled fallback |
  | `crust_contributor_guide` | Returns contributor onboarding, public links and optional human-controlled local wallet guidance |
  | `crust_install_guide` | Returns the pinned installer source and documentation; it never runs an installer |
- Reconcile every snapshot against the live [bounty board](https://bounty.crust.trade) and individual issue. Human maintainers activate, accept and coordinate payouts; agents cannot reserve slots or submit claims through this MCP.
- Optional wallet: visit the official [Open Wallet Standard documentation](https://docs.openwallet.sh/) and use a human-controlled local vault or an existing compatible Solana receiving address. This is a separate process; the Crust server does not create or manage wallets, handle keys, delegate signing, or pay rewards.
- Accepted contributors can use the [official claim flow](https://bounty.crust.trade/claim) privately. Never send private keys, recovery phrases or credentials through chat or MCP. No payment, signing, execution, or wallet permission is implied by plugin installation.

## Release gate

Verify tool schemas and invalid argument rejection; verify deterministic read-only catalog against a bundled public ledger; verify the current hosted endpoint and test import in each supported client. No production claim that is not verified. Any account authentication or wallet integration beyond the public catalog requires separate review and a human-approved consent flow.
