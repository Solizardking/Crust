# Build receipts

A build receipt records what a Solana repository built: the commit, lock files, tools,
program hashes and the exit codes of your checks. It works for any repository, with or
without Crust code. It needs no wallet, key or network.

## Make one in GitHub Actions

Build your program first, then add this step. Replace `COMMIT` with a reviewed full
commit SHA of this repository.

```yaml
      - uses: Solizardking/Crust@COMMIT
        id: receipt
        with:
          mode: receipt
          programs: target/deploy/my_program.so
          checks: |
            cargo test --locked
      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2
        if: ${{ !cancelled() && steps.receipt.outputs.receipt != '' }}
        with:
          name: build-receipt
          path: ${{ steps.receipt.outputs.receipt }}
```

| Input | Meaning |
| --- | --- |
| `programs` | Built `.so` files, one path per line. Required. |
| `checks` | Commands to run first, one per line. The receipt is written even if one fails, and then the step fails. |
| `files` | Other files to hash. Root `Cargo.lock`, `Anchor.toml` and `rust-toolchain` files are always included. |

**Never put a secret in `checks`.** The command text is stored in the receipt.

The `digest` output is the SHA-256 of the receipt file. In a `pull_request` job, GitHub
checks out a temporary merge commit by default. Make release receipts from a pushed commit
or tag instead.

## Make or check one locally

`scripts/build_receipt.py` is one file. It needs Python 3.10+ and git; `create` also needs
Bash if you give it checks.

```sh
python3 build_receipt.py create --program target/deploy/my_program.so \
  --check "cargo test --locked" --out receipt.json

python3 build_receipt.py verify receipt.json --root path/to/checkout --digest EXPECTED_SHA256
```

To check someone's build, check out the commit in the receipt, build it yourself, then run
`verify`. A program you haven't built is reported as missing. `verify` never runs the
commands in a receipt.

To compare with a deployed program, save its bytes with `solana program dump PROGRAM_ID
onchain.so` and add `--dump onchain.so`. On-chain data can end in zero padding, so this
compares hashes with trailing zero bytes removed (`trimmed_sha256`).

## What it does not show

- **It is not signed.** Anyone can write a receipt. Get the digest from a source you trust.
- **It does not prove the program came from the commit.** Rebuild to check that. Builds can
  differ between machines, so a different hash isn't always a bad sign.
- **It does not say a program is safe, audited or deployed.**

Nothing is published on-chain. `authorization` is always `false`.
