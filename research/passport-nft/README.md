# Passport cards: what is proved, tested and trusted

**Status: the first card is on Devnet, at [`GTZ9xgfPsyYDtduXro8VBrr1XUms9hKMpiFyCpUivB6C`](https://explorer.solana.com/address/GTZ9xgfPsyYDtduXro8VBrr1XUms9hKMpiFyCpUivB6C?cluster=devnet).** Crust's test wallet minted it on 2026-12-31 for 0.0024 test SOL. It isn't locked, so that wallet can still change its name and address. [The receipt](evidence/devnet-mint.json) has the transaction and the account. There is none on Mainnet; [this local page](mainnet/README.md) is how the owner can mint one.

A card puts a proof passport into a Metaplex Core asset. [How to use it](../../docs/passport-cards.md).

## Proved in Lean

Lean 4.36.0 accepts 38 theorems, with no axioms besides its own three (`propext`, `Classical.choice`, `Quot.sound`). `lean/Audit.lean` prints them all.

| Theorem | In words |
|---|---|
| `decode_encode`, `encode_decode` | A commitment has one spelling, and accepted bytes have one meaning. |
| `encode_inj` | Changing any field changes the bytes. |
| `Asset.read_write`, `Asset.write_read` | The same for the account bytes of the two asset forms that we read. |
| `verify_iff` | A card passes exactly when the network, the program, the issuer, the name, the address, the metadata and the picture all match. |
| `wrong_network`, `wrong_program`, `copy_refused` | A card from another network, another program or another minter is refused. |
| `one_card` | One asset can't pass with two different sets of files, unless SHA-256 collides on those very files. |
| `holder_does_not_matter` | Passing a card on changes nothing that it says. |
| `repeated_needs_replay`, `unreviewed_stays_unreviewed` | "Repeated by someone else" is printed only when that check says so, and never on an unreviewed card. |
| `no_second_issue`, `history_only_grows`, `withdrawn_for_good`, `only_the_issuer`, `refused_changes_nothing` | Rules of the published list of issued cards. |
| `holder_cannot_edit`, `locked_for_good` | About a small model of three Core instructions. |

The checker in `lean/Main.lean` runs the same functions that the theorems are about, compiled by Lean.

## Tested, not proved

- The browser code (`site/card.js`), the Python generator and the Lean checker give the same verdict on 15 accounts, the same headline for all 68 cards, and the same answer for 300 damaged commitments. The SHA-256 in the Lean checker agrees with Python's on 29 inputs.
- The real Core program, in a local VM, made and changed the accounts in `evidence/core-local.json`. The transaction came from the page's own code. A stranger couldn't take the card, a holder couldn't rename it, and nobody could rename it after the lock. The VM shows the issuer passing the card on and a copy being renamed, so the refusals aren't just broken requests.
- The official SDK, `@metaplex-foundation/mpl-core` 1.10.0, reads the same owner, minter, name, address and lock from those accounts.
- `page_test.js` drives the page in Chromium with a stand-in wallet.

## Trusted

SHA-256, Lean's compiler, the Core program, Solana, and whichever RPC server answers. The program is Metaplex's: Devnet and Mainnet run the same bytes, SHA-256 `af40bd111c783e4c4bf28fa1d36297db012cfcc3838a75a3a5a8361546742eb4` without the zeros at the end (read on 2026-12-31). Its owners can replace it. Nothing here proves it.

## Not shown

- That a program with a card is safe, or that its proof was repeated. The first card's own proof was run only by its author's side.
- That nobody mints a copy. "One card for each passport" is a rule of our list, not of the network. An issuer program written in Crust would enforce it, and that is the next step.
- That the card is the first of its kind. Nobody has searched for earlier ones.
- Anything on macOS or ARM64, in Safari or Firefox, or with a real wallet.

## Run it

```bash
python3 scripts/passport_card.py --check
```

```bash
PYTHONPATH=.:sdk/python python3 -m unittest tests.test_passport_card
```

```bash
cd research/passport-nft/lean && lake build && lake env lean Audit.lean
```
