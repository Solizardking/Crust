# Devnet keeper fee journal (proposed, not deployed)

The keeper holds only test SOL for fees. The 0.4 test-SOL/day cap counts settled fees for the recorded UTC block day, plus all unresolved reservations, regardless of day. A finalized failed transaction still pays a fee and is not successful progress. Before any submission, query each exact message and atomically reserve every signature and fee bound in the batch; if any quote, budget or balance check fails, none leaves. A response timeout, RPC rejection, missing confirmation, process death, or missing finalized transaction metadata never gives a free retry. Unknown/never-landed reservations are deliberately retained. Reconciliation rotates through bounded pages so an old unresolved signature does not indefinitely hide newer finalized fees. If enough unknowns accumulate, the keeper halts: an independently reviewed archival reconciliation and explicit owner recovery are required, rather than guessing that an unknown transaction was not charged. No automatic write-off is implemented. A finalized actual fee above its reservation creates a durable journal fault and prevents new submissions; a trustworthy network quote remains an assumption.

The SQLite journal is written before submission, uses BEGIN IMMEDIATE and synchronous=FULL, and is keyed to the expected genesis/wallet and unchanged cap. Use a single persistent local volume for the existing wallet and journal, one operator (exclusive same-directory process lock; different volumes cannot share the fee payer), synchronized UTC clock, no other process spending from that fee wallet, and a trusted RPC. These conditions are required for the bound. No independent public chain or durability stress qualification yet. On existing installations do not just restart with zero history: stop the legacy writer, verify historical signatures/fees and that all prior in-flight transactions are finalized or conclusively expired, then have the operator record a conservative owner-verified carry-in using the paired one-time --initial-reserved-today and --initial-reserved-day options for the checked UTC day. If this cannot be established, do not migrate. Never automatically recreate a lost/corrupt journal, never copy keys, never clear journal faults automatically, and never use mainnet. Remove both initialization arguments from the persistent command after migration. The owner must approve the migration and service rollout separately. An empty/new wallet is not a shortcut to spending.

Health retains spent_today as the budget commitment (settled plus pending). settled_today and pending_reserved expose the distinction. Keep the existing 30-second price safety rule intact. Rehearse migration, restart, slow/missing RPC, failed finalized transaction, late finality, cap and no-progress offline first. Tests use a fake RPC and disposable fixture keys only.

Run from repository root:

    PYTHONPATH=research/percolator-oracle/m28/keeper python -B -m unittest -v test_fees test_keeper

Whole M27/M28 suites, Docker build, public Devnet soak, operator migration, and external review remain separate gates.


## Reconciliation with the one-step keeper (#1327)

The keeper's seven competing refresh copies are unchanged. Confirmation polling
stops when all submitted statuses are confirmed/finalized (including failures).
A successful execution, an expected custom NO_PROGRESS refusal, another failure,
and an unknown submission are distinct outcomes. All finalized fees are charged
once, regardless of outcome; confirmed-but-not-finalized reservations continue
to count. Only successful execution is a success. Expected all-refused whole
refresh batches may enter the existing bounded retry/readback path; arbitrary
failures stop the round. An actual market readback, not a refusal, determines
whether the round finishes open. Fee quotation, balance checks and finality
reconciliation add RPC latency; the previous one-step model's availability
percentages do not establish availability for this revision.

The existing M28 LiteSVM keeper network model has been adapted to use synthetic
exact signatures, fee quotes, a separate modeled finality delay and a disposable
journal. It is not a Devnet test and may not be directly comparable to earlier
modeled results. Never use the live keeper entrypoint as a regression test.

## Competing keeper review (#1344)

The independent clean Linux x86_64 replay of exact competing head ab096bc9db335b992b79c55800235e94b65ed4b1 passed its 55 tests in 22.063 seconds and all 22 checksums. Its atomic batch idea, process-crash tests and modeled balance accounting are valuable. Do not merge both competing fee-book schemas. This branch retains the conservative schema and explicitly adopts batch atomicity, while preserving exact-message quotes, distinct execution outcomes, rotating reconciliation and no automatic write-offs.

A focused synthetic negative demonstrated that two status-null expiry looks can release a genuinely landed 50-lamport fee if history is missing; an equal deposit hides the deficit from aggregate balance audit, and subsequent settlement of a released signature is silently ignored. Height margins alone do not prove absent history. A balance audit is a useful anomaly detector, not proof of no missed fees. The alternative ADOPT_WALLET path estimates carry-in by counting confirmed address history times a fixed fee plus 64 speculative entries, rather than actual finalized metadata, and is not a sufficient migration gate. This branch retains the independent-history worksheet and refuses migration on an unspecified/stale UTC day, unresolved history or missing review.

Exact per-message quotes may increase latency compared with the alternative's single representative quote; no availability claim transfers. Unknown reservations may accumulate until budget exhaustion; retain them rather than silently releasing a paid fee. Long-run availability, exact ELF and owner ARM64/Docker replay remain gates.
