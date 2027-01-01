# Two more system calls: Keccak-256 and SHA-512

A v3 program in the Crust bank can now call `sol_keccak256` and `sol_sha512` ([hash_calls.py](hash_calls.py)). That makes 25 of the 44 system calls that
Agave 4.5.2 knows. 11 of the 99 programs in the [Devnet sample](shadow-after-clock.json) name `sol_keccak256`.

Both take the same steps and cost the same as `sol_sha256`: 85 units, and for each piece half its length, at least 10.

**716 transactions give the same error, fee, units and account bytes as Agave 4.5.2** ([hash-receipt.json](hash-receipt.json)): 116 named cases and 600 random
programs. 142 of them fail in both, for example because the list is at an odd address, or one unit is missing. `test_hash_calls.py` changes 12
rules one by one, and each change is noticed.

## Where the line is

- **`sol_blake3` is still refused.** It is switched off on Devnet and on Mainnet. `sol_sha512` is switched on in both (read on January 1, 2027, accounts
  `6CSztLtGqDRdqDK5j62DyUPoz3w1yQv2VyPhWvdjJaBF` and `s512oDwgx8hjMnaQjXfqqrZroVj4HvC6TkN3iSSWXCh`, from one public server).
- The hashes come from pycryptodome 3.23.0 and Python's hashlib. Nothing here proves them. The comparison shows the same bytes as Agave.
- Only banks made from `HashBank` have the two calls. The CV-16 and CV-17 banks, their tables and their receipts are as before.
- No more Devnet transactions run because of this. Those programs also need the data of their accounts, which a block does not hold.
- This is not a validator, and it does not vote.

## Run it

```bash
pip install pycryptodome==3.23.0
export PYTHONPATH=.:sdk/python
python -m unittest research.cv17.test_hash_calls              # no Agave needed, it uses the receipt
cargo +1.99.1 build --release --locked --manifest-path research/cv17/agave/Cargo.toml
python -m research.cv17.hash_reference --agave research/cv17/agave/target/release/crust-cv17-agave > new.json
```

`reference_executable_sha256` names the program built here on x86-64 Linux. Another machine builds another file, and everything else in the receipt must be the same.
