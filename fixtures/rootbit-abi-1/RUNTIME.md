# Rootbit's vault with the Crust clients, at runtime

The v1 and v2 fixtures compare encodings. This check runs the program.
[`native/rootbit_vault_runtime.py`](../../native/rootbit_vault_runtime.py) compiles Rootbit's
[`vault.root`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/protocols/rootbit-abi-1/vault.root)
(SHA-256 `34c99a4a3de7bc158024ac52708dd385f0c1630ea1f2eebf41e440ceb3ae4a1b`) with Rootbit 4.0.0 and
calls it in LiteSVM. The generated TypeScript and Rust clients in [`v2/clients`](v2/clients) supply
the instruction bytes and the account metas.

```sh
git clone https://github.com/SrMessiSOL/rootbit-tools /tmp/rootbit-tools
git -C /tmp/rootbit-tools checkout 20ccc26835db8e7aab70d1988be633579abcb01f
python3 -m pip install solders==0.29.0
ROOTBIT=/tmp/rootbit-tools python3 -m native.rootbit_vault_runtime --check
ROOTBIT=/tmp/rootbit-tools python3 -m unittest -v tests.test_rootbit_vault_runtime
```

After each call it compares the status, and the data, owner and lamports of all four accounts.
Rootbit's own eight cases must also match the statuses, balances and wire hash in its
[`execution.json`](https://github.com/SrMessiSOL/rootbit-tools/blob/20ccc26835db8e7aab70d1988be633579abcb01f/reports/c03/execution.json).
[The receipt](../../native/receipts/rootbit-vault-runtime.json) has the hashes and counts.

## Found on the way

The TypeScript client does not reject a `u8` outside 0 to 255. It packs `bump: 256` as 0 and
`bump: -1` as 255. ABI 1.0 says that an encoder must reject both. The vault does not read
`bump`, so no result here depends on it. The Rust client takes a `u8`, so it cannot be given such a value.

## Not covered

- Signatures are not checked, and nothing is sent to a network.
- All three custom errors come before the only write, so this does not show a rollback after a write.
- One program with one instruction. No PDA, no CPI and no other account layout.
- The expected results for the added cases come from a Python reading of the rules in `vault.root`.
