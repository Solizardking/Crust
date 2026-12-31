# Proof obligations

Lines are in [Agave 4.5.2](https://github.com/anza-xyz/agave/tree/cc3309b573fc46ea7e5beece3bcfb2b455cf3599) `cc3309b5`. **Proved** is about the Lean model. **Compared** means the same answers as Agave's code on the inputs in `qualification.json`. **Read** means that the source was read and the rule written down.

## Stake and certificates

| Property | Status | Lean | Agave |
|---|---|---|---|
| Two sets overlap by at least `A + B - total` | Proved | `intersection_weight` | |
| 80/80 ≥ 60, 80/60 ≥ 40, 60/60 ≥ 20, Tower > 1/3 | Proved | `Quorum.lean` | |
| Repeated voters, mixed epochs, inclusive ⅔ break it | Counterexamples | `Quorum.lean` | |
| Thresholds 60 / 80 / 82, inclusive | Compared | `Kind.pct`, `admit` | `votor-messages/src/certificate.rs:111`, `bls-cert-verify/src/cert_verify.rs:121` |
| Bitmap codec, both bases | Compared | `decode` | `solana-signer-store` 0.1.0 `decode` |
| A validator counts once | Proved | `mark_lt`, `admit_sound` | |
| Unknown rank, wrong base, nobody signed: refused | Proved, compared | `admit_sound` | `cert_verify.rs:74` |
| Signed bytes | Compared | `message` | `votor-messages/src/wire.rs:426`, `:555` |
| Votes of another kind, slot, block or network never share bytes | Proved | `message_inj` | |
| Ranks: stake down, key up, doubles dropped | Compared, one validator only | `receipt.py` | `runtime/src/epoch_stakes.rs:70` |
| BLS signature | Agave's crate; a premise in Lean | `bridge` | `cert_verify.rs:74` |

## Votor safety

Theorem: `votor_safety`. The premises are the fields of `Rules`.

| Rule | Status | Agave |
|---|---|---|
| One notarize or skip per slot | Read | `votor/src/vote_history.rs:205`; first votes of others: `bls-sigverify/src/vote_pool.rs:157` |
| Finalize only the own block, once notarized, and nothing else in the slot | Read | `votor/src/event_handler.rs:856` |
| Safe to notarize: 40%, or 20% with 60% together with skip | Read | `votor/src/consensus_pool/slot_stake_counters.rs:116` |
| Safe to skip: 40% without the largest block | Read | `slot_stake_counters.rs:139` |
| Inside a window the parent is certified before a fallback vote | Read | `votor/src/consensus_pool_service.rs:472` |
| First slot of a window: parent certified, slots between skipped | Read | `event_handler.rs:768`, `vote_history.rs:193` |
| Or the parent of a block already finalized | Read; proved to come back to the rule above | `event_handler.rs:625`, `first_ready` |
| Later slots: parent is the own block one slot before | Read | `event_handler.rs:768` |
| Fast final, or finalize and notarize | Read | `runtime/src/validated_block_finalization.rs:88` |

| Property | Status | Lean |
|---|---|---|
| A slot has at most one final block | Proved | `finalized_unique` |
| A final slot is never skipped | Proved | `finalized_excludes_skip` |
| Final blocks lie on one chain | Proved | `votor_safety` |
| Two fast receipts name blocks on one chain | Proved, given `bridge` and true tables | `fast_receipts_agree` |
| The 20% bound cannot be loosened to "at most" | Counterexample | `twenty_percent_breaks_safety` |

Eleven controls each weaken one rule or threshold. The proof fails every time. That shows that the proof uses the rule; it does not by itself show that the weaker statement is false.

## Tower, history

| Property | Status | Lean | Agave |
|---|---|---|---|
| Vote transition | Compared, 240,000 votes | `Tower.step` | `programs/vote/src/vote_state/handler.rs:554` |
| Old slots refused; slots rise; depth and confirmations ≤ 31 | Proved | `stale_refused`, `reachable_good`, `reachable_bounds` | |
| Root never goes back; a vote that locks is never dropped | Proved | `root_monotone`, `locked_kept` | |
| Last locked slot is `slot + 2^conf` | Proved | `expiry_edge` | |

## Open, in this order

1. Several validators on one machine: skips, slow finalization, late messages, restarts.
2. Ancestry: tie a certificate's block to its parent from the block's own bytes, then move a checkpoint forward.
3. Stake of later epochs from a replayed bank.
4. That Agave's vote decisions follow `Rules`, on recorded traces.
5. Migration from Tower, liveness under stated timing.
6. A typed `LegacyTower` / `AlpenglowVotor` / `Unknown` status in the SDK, observer and MCP.

The decoders of legacy vote and stake accounts are [#1357](https://github.com/Solizardking/Crust/issues/1357) and are left to its contributor.
