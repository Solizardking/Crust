# CV-09 M1a: published documentation balance projection

A deliberately narrow next step after M0: independently published numeric observations from the example in [Solana RPC JSON structures, confirmed blocks](https://solana.com/developers/docs/rpc/json-structures#confirmed-blocks), accessed 2026-12-28. The three pre/post balance rows and 5,000-unit fee are retained; account labels are anonymized, slot is local fixture metadata and all other transaction and block fields are excluded. This is a projected example, not a full or authenticated block capture. The fixture bytes are pinned in the receipt; no claim is made that the mutable documentation page is content-addressed.

The existing SQLite observer consumes the fixed projected example and checks the resulting state and clean reopen against the documented post balances. This does not validate transaction execution, the whole RPC schema, live state, a validator or any security property. It is not a general parser. Broader independent offline reference fixtures and real client integration remain outstanding.

From repository root, standard-library Python only:

    python3 -B -m unittest research.cv09.test_replay research.cv09.m1.test_doc -q
    python3 -B -m research.cv09.m1.replay_doc

Compare the second output to `research/cv09/m1/receipt.json`. No RPC or real transaction execution is performed.
