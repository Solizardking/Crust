# Passport cards

A card is a proof passport as a picture that a Solana wallet can hold. It uses the Metaplex Core standard.
[crust.trade/proofs](https://crust.trade/proofs) shows the card of every passport. At [crust.trade/mint](https://crust.trade/mint) you can mint a copy on Devnet with your own wallet, or check a card.

A card is not the proof. It isn't an audit either, and owning one gives no role, vote or payment.

## Make one for your own proof

You need Python 3.10 or newer, a checkout of this repository, and a place on the web for two files.

1. Copy [facts.json](passport-card-example/facts.json) next to your program and your receipts, and fill it in. `program` and `receipts` name files in that folder. Use `""` and `[]` if you have none. `not_shown` must say at least one thing that your evidence does not show.
2. Make the card. `--base` is the folder on your site where the files will be.

   ```bash
   python3 scripts/passport_card.py make facts.json --base https://example.com/cards/ --out card
   ```

3. Put both files in that folder on your site, under the names they have.
4. Open [crust.trade/mint](https://crust.trade/mint), choose "Use a card about your own work", pick both files and mint.

Your card says "Not reviewed by Crust", and every check on it says "not run", because nobody here ran one. To get a reviewed passport, open a pull request that adds your receipt. `docs/proof-passports.md` explains what a review looks at.

## Check a card yourself

```bash
python3 scripts/passport_card.py verify card/<name>.json
```

This rebuilds the metadata and the picture from the commitment and compares every byte. It identifies the files. It doesn't repeat the proof.

## How a card is tied to its evidence

- The network holds a name and a web address. The address ends with the SHA-256 of the metadata.
- The metadata ends with the commitment: passport ID, commit, program hash, receipt hashes, the eight checks, what isn't shown, and the SHA-256 of the picture.
- The passport ID leads to the page with the receipts and the commands.

So a changed file no longer matches its address. The address on the network can still be changed by whoever minted the card, until they lock it. The check page says which it is.

Anyone can mint the same files. An original is one whose minter is the wallet named in [issued.json](../site/cards/issued.json). The first one is `GTZ9xgfPsyYDtduXro8VBrr1XUms9hKMpiFyCpUivB6C` on Devnet: paste it at [crust.trade/mint](https://crust.trade/mint) to check it.

What is proved about this, and what isn't: [research/passport-nft](../research/passport-nft/README.md).
