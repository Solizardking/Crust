# CV-14 M1: a local bank interface with complete account state

`bank.py` runs a small set of transactions on complete accounts and computes the result itself. `reference.py` runs the same transactions through Agave's transaction code, in memory, using LiteSVM from solders 0.29.0. `replay.py` compares the two after every transaction.

Earlier milestones compared balances or one program's data. This is the first one in the stack that computes admission, fees, rollback, rent rules, owners and account data.

It is not a validator, and its state digest is not a Solana bank hash.

## Run it

From the repository root, with the packages in `native/requirements-install.lock`:

```sh
PYTHONPATH=.:sdk/python python -B -m unittest research.cv14.m1.test_bank
PYTHONPATH=.:sdk/python python -B -m research.cv14.m1.replay > /tmp/cv14-m1.json
cmp research/cv14/m1/receipt.json /tmp/cv14-m1.json
```

It takes about two seconds and uses no network, key or signature.

## The interface, `crust/local-bank/v1`

| Part | What it holds |
| --- | --- |
| `Config` | Lamports per signature and rent per byte. Read from the reference or a capture |
| `Account` | `lamports`, `data`, `owner`, `executable`. `None` means the source did not record the field |
| `Transaction` | A fee payer and the SDK's `Instruction` values, unsigned |
| `Outcome` | `status`, `error`, `fee`, `units` |
| `Bank.snapshot()`, `Bank.restore()` | The state as JSON with its digest. A changed snapshot is refused |

`status` is `processed`, `failed` (the fee is kept and everything else is undone) or `rejected` (nothing changes).

Two exceptions are not outcomes. `Unsupported` means the transaction is outside the interface. `NotObserved` means the input leaves out a field the calculation needs. Neither changes the state.

Lamport arithmetic is in [`rules.crust`](rules.crust), compiled by Crust to checked Python. The rest is ordinary Python and has not been proved.

## What is supported

| Area | Status |
| --- | --- |
| System Program transfer and create-account, in any order in one legacy transaction | Calculated and compared |
| Fee per signature, kept when a transaction fails | Calculated and compared |
| Refusal before execution: no payer, too little for the fee, payer left below the rent minimum | Calculated and compared |
| Rollback, rent minimum after a transaction, removal of empty accounts | Calculated and compared |
| Error, index of the failing instruction or account, compute units | Calculated and compared |
| Other System instructions, other programs, `.crust` programs | `Unsupported` |
| Fee payers with data, nonce accounts, read-only transfer accounts, executable accounts | `Unsupported` |
| Versioned messages, lookup tables, priority fees, compute budget | Not representable |
| Signatures, blockhash age, duplicate transactions | Not checked |
| Who receives the fee, `rent_epoch`, logs, sysvars, slots, epochs | Not modelled or compared |
| Block production, parallel execution, ledger, bank hash, consensus | Not present |

## Evidence

[`receipt.json`](receipt.json) records:

- 33 named cases, with the outcome of each.
- A fixed series of 400 transactions: 276 processed, 117 failed, 7 rejected. All 108 accounts are compared after each.
- A bank restored from a snapshot after transaction 200, which reaches the same digest after each remaining transaction.
- The two owner captures from Agave 4.5.2. They hold balances only, so data, owner and executable are marked `assumed`. The calculated balances and fees equal the observed ones, and so do the compute units where they were recorded, in slot 754. Slots between 754 and 1857 were not observed.

LiteSVM uses Agave's code but is not a validator. The captures are the only results here from Agave itself.

## Not the rules of Agave 4.5.2

LiteSVM in solders 0.29.0 contains older Agave code. Two of the 33 cases come out differently on Agave 4.5.2: a payer left below the rent minimum is rejected there, and a missing payer has another error name. This interface stays as it is, because it matches its reference. [CV-14 M2](../m2/README.md) has the newer rules as `crust/local-bank/v2`.

## Next

[CV-14 M2](../m2/README.md) stores blocks, recovers them after a forced exit, and compares with Agave 4.5.2. After that, add one `.crust` program, with an independent sBPF interpreter. Until then, programs stay `Unsupported`.
