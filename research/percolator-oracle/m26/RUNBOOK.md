# Devnet runbook for the owner

**NO-GO today.** Read [devnet-manifest.json](devnet-manifest.json) first. Every gate there must say `passed`, and somebody other than the author must have repeated the rehearsal. An agent never runs part 3 to 6. All keys are new and for Devnet only. Never use a mainnet key or real SOL.

## 1. Check, without a wallet

```bash
solana --version
```

```bash
solana --url https://api.devnet.solana.com genesis-hash
```

It must print `EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG`. Agave 4.5.2 is what the rehearsal used.

## 2. Build the file twice

```bash
git clone https://github.com/aeyakovenko/percolator-prog.git wrapper && cd wrapper && git checkout --detach 121d73ae4320e5539832b96e4b8eb1d0f6c7965d
```

```bash
cargo build-sbf --tools-version v1.58 --arch v3 -- --locked
```

```bash
shasum -a 256 target/deploy/percolator_prog.so
```

It must be `ac0907b074dc992508bb04e1efafd10f2ef2c84891cddbb385e1908539b7627a`, 1,354,568 bytes. **Any other result means stop.** Do the same in a second folder.

## 3. Keys (owner only)

```bash
mkdir -m 700 ~/crust-devnet && solana-keygen new -o ~/crust-devnet/payer.json && solana-keygen new -o ~/crust-devnet/program.json
```

Keep them out of every repository and chat. Get test SOL for the payer from the official Devnet faucet. The program account needs about **3.49 test SOL**, and the rest less than 0.1. Set a limit of 4 test SOL.

## 4. Deploy (owner only, after a written GO)

```bash
solana --url https://api.devnet.solana.com --keypair ~/crust-devnet/payer.json program deploy target/deploy/percolator_prog.so --program-id ~/crust-devnet/program.json
```

If it stops halfway, `solana program show --buffers` lists what is left, and `solana program close --buffers` returns the test SOL.

## 5. Check the deployed program

```bash
solana --url https://api.devnet.solana.com program dump "$PROGRAM_ID" deployed.so && shasum -a 256 deployed.so
```

It must be the hash of part 2. Record the program address, its data account, the authority and the transaction. A deployed program is **not** a market.

## 6. The market (owner only, a second GO)

The steps and their order are those of `rehearse.py`. That script can only send to `127.0.0.1`, on purpose. A tool that prints the unsigned Devnet transactions for review does not exist yet.

The market can only be set up while the price account is less than 30 seconds old. Devnet's own price was 13 to 50 minutes old on December 30. So somebody has to hand on a new price first, and again before every crank.

## Stop and go back

| When | Do |
|---|---|
| A hash, a genesis hash, an authority or an account is not as expected | Stop. Send nothing more |
| The price account is old or has another owner | The market refuses it by itself inside 60 slots. After that it uses its own average, so stop cranking |
| Something is wrong with the program | `solana program close "$PROGRAM_ID" --bypass-warning` with the authority. It returns the test SOL and **is final**: the address cannot be used again |

The rehearsal closes the program at its end and checks that a crank is then refused. No step here is for mainnet.
