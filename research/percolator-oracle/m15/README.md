# M15 · What the evidence for M0 to M14 shows

This lists each recorded claim, the files behind it, and whether anyone can check it from this repository. It is documentation. It changes no market, price or program code.

**Nothing here is ready for a live market or mainnet.** No price source is authenticated by a compiled program, and no market has run with real data.

| Status | Claims |
| --- | --- |
| **Reproduced** from the pinned files | M0, M1, M3, M4, M6, M7 and the signature part of M12: the same receipts, byte for byte. M2: Lean 4.36.0 accepts the five theorems. M8: the market counts. M11: the offline tests. M12 and M13: the hashes of the two archived price accounts |
| **Reported**, not checked again | M9: document review. M10: the owner's list of 22 symbols. M12: the Percolator wrapper, 6,336 units. M13: the local market, 50,827 units. M14: historical genesis and owner Linux ARM64 RPC simulation (50,827 CU; original artifact hashes independently inspected, not a fresh independent run) |
| **Missing** from the repository | M8: the raw Backpack response and the two owner captures. M14: the Mac receipt, 52,712 units |
| **Failed** | M8: Raydium and Sunrise coverage. M10: the private provider check, HTTP 403 and 401 |
| **Not run** | Independent reproduction of the owner Linux ARM64 market simulation. Hosted checks: no job has started, because the account is locked over billing. Independent review of M11 to M14 |

"Reproduced" means that the author's side ran it again on Linux x86-64. It is not an independent review.

## Points to keep apart

- **Two kinds of price.** M13 uses two archived accounts, unchanged. The M14 check changes the timestamps to make a fresh update, so its price is a made-up fixture.
- **Whether a price was on mainnet** rests on one public RPC server. The archive shows only that the bytes match their hash.
- **The M13 receipt** was recorded with `replay_market.py` as it was in `81cea3fa`. M14 changed that file. Its README says that M13 still replayed, but no new receipt was recorded.
- **The proofs** cover small made-up records. They do not cover Percolator, and they do not show that a price is right.

## Before any release decision

1. An independent review of M11 to M14. M14 is reserved for [PO-EVID-02](https://github.com/Solizardking/Crust/issues/1146).
2. The missing receipts and captures, added with private details removed.
3. Independently repeat the owner Linux ARM64 market RPC result and regenerate M13 with the current runner. The owner Linux result is now recorded in #1195; the original artifact archive was independently checked offline.
4. The provider's written answer on access and permitted use.
5. A review of the wrapper's interface and of what the proofs assume.
6. Hosted checks that have run.

## M17 qualification gates

- Verify an original, unmodified authenticated SOL/USD receiver update, pin the receiver and wrapper identity and prove the source-to-market binding against the actual ABI; do not claim the timestamp-rebased M14 fixture is a live or authenticated update.
- Use test-only balances and local execution. Verify receipts for a private market lifecycle and separate replay from formal proof. Keep live feeds, authority changes, deposits, positions, settlement and voting on public networks disabled pending independent evidence and owner approval.
- Resolve the missing Mac and raw-provider receipts, independent wrapper review, and hosted CI before any production release.

## Check it

From the repository root, with Python only:

```bash
python3 research/percolator-oracle/m15/manifest.py
python3 -m unittest discover -s research/percolator-oracle/m15
```

This confirms that every file still has its recorded hash and that each number quoted in [manifest.json](manifest.json) is the one in the receipt. It does not run the milestones. Their own READMEs say how.
