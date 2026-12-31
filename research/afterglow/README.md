# Crust Afterglow

Evidence for Solana's current consensus, Alpenglow/Votor, that you can check yourself. Independent work: not from Solana, Anza or anyone upstream.

**Voting with this: NO-GO.** Nothing here votes, signs, sends or holds a key.

What is new here:

- **A finality receipt from real bytes.** A local Agave 4.5.2 node with Alpenglow on finalized blocks. `receipt.py` checks its certificates and starts from one trusted value, the genesis hash. The network id, keys, stake and ranks all follow from that. 127 of 194 certificates pass; the other 67 are refused, because genesis does not fix the stake of their epoch.
- **A safety proof of Votor in Lean.** With less than 20% faulty stake, any two finalized blocks lie on one chain. Agreement is the conclusion, not a premise. At exactly 20% it is false, and there is a counterexample.
- **The program that decides is the program that was proved.** It gives the same answer as Agave's crates on 12,000 made-up certificates, and the same Tower as Agave on 240,000 votes.

| Question | Answer | What is missing |
|---|---|---|
| Tower: is one vote's transition proved? | YES, as a model | Fork choice, threshold and switch checks |
| Tower: is optimistic safety proved? | NO | Not started; Tower is history on mainnet |
| Votor: is certificate admission proved? | PARTIAL | BLS is checked by Agave's crate and is a premise of the proof |
| Votor: is safety proved? | YES, for the listed rules | That Agave's code follows the rules is read, not proved |
| Votor: is liveness proved? | NO | Not started |
| Migration from Tower | NO | Only the arithmetic, 82% against 38% |
| Source and model the same? | PARTIAL | Compared on inputs, not proved |
| Other machines | NO | Linux x86_64 only; macOS and ARM64 not run |
| A certificate of a public network | NO | Its bytes are read, but not verified: see below |
| Live voting | **NO-GO** | All of the above, and an outside review |

The local node is **one** validator with all the stake. Its certificates show that the bytes, messages, signature and stake lookup are right. They show nothing about several validators agreeing. It finalized every block the fast way (80%), so the slow way (two certificates at 60%) is only tested on made-up certificates.

**Public chain.** Mainnet and Devnet each hold the certificate that ended Tower, in account `42Ym56TQ7AKFThRv5nyoSABq5ZPgE2TLKo8BALZEtoU1`: mainnet slot 459,652,999 with 446 of 672 ranks signing, Devnet slot 504,148,999 with 11 of 17 signing. Public RPC no longer has the stake order of that epoch, so the ranks cannot be tied to keys. A search over today's keys of the Devnet voters found no match either. Both files are in `evidence/public-chain`, unverified.

- [PROOF-OBLIGATIONS.md](PROOF-OBLIGATIONS.md): each property, its status and its source line
- [TRUST-MODEL.md](TRUST-MODEL.md): what you have to believe
- [REPRODUCE.md](REPRODUCE.md): commands for Linux and Mac
- [m0/](m0/): the starter by the owner, unchanged
