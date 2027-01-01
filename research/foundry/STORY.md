# Drafts for the owner

Nothing here is published, and nobody was invited. Every number comes from
[`evidence/foundry`](../../evidence/foundry). Show real captures of the page. Label anything else "mockup".

## Demo, 30 seconds

| Seconds | On screen | Said |
|---|---|---|
| 0 to 5 | `/foundry`, step 1 | "This fund pays every invoice once. How do you know?" |
| 5 to 11 | Step 2, the rules | "Here is the rule, in the program itself." |
| 11 to 18 | Step 4, prove | "A prover checked it on the compiled bytes. Lean checked a model of it." |
| 18 to 24 | Step 5, verify | "1,200 calls, in our bank and in Agave. No difference." |
| 24 to 30 | Step 6, the passport, with "Not audited" in view | "Nobody else has repeated it yet. You could be the first." |

## Recorded: 57 seconds

[`film.js`](film.js) records the real page and a real run from a clean copy, frame by frame. Captions, the pointer and the
yellow label are added. One wait of 18 seconds is skipped, and the film says so. The video is not in the repository.

## Another film, 55 seconds, not made

| Seconds | Picture |
|---|---|
| 0 to 6 | Black. The two-claw Crust lobster holds one invoice. Text: "Will it pay twice?" |
| 6 to 14 | The source, then the 8,584 bytes. Capture of step 3 |
| 14 to 24 | The seven rules light up one by one in green `#14F195`. Capture of step 4 |
| 24 to 34 | The same call runs on the left in Crust and on the right in Agave. Mockup, labeled as such |
| 34 to 42 | The gap, in plain words: "No theorem connects the bytes and the model. We only compared them." |
| 42 to 50 | A browser hashes the files. Six green marks. Capture of step 6 |
| 50 to 55 | Purple `#9945FF` on black: "Don't trust the developer. Verify the software." / crust.trade |

## Short post

> One small Solana program, all the way: source, bytes, proof, replay, passport.
>
> 7 of 7 rules proved on the compiled bytes. 8 theorems about a model in Lean. 1,200 test calls, the same in our bank and in Agave 4.5.2.
>
> Not audited, and nobody else has repeated it yet. Here is how you can: [link to the draft]

## The Crust Proof Challenge, a proposal

Free and voluntary. No prize, no token, no promise. It does not replace the Independent Replay Challenge that the owner
opened on [#1453](https://github.com/Solizardking/Crust/pull/1453) (with a form for results in
[#1455](https://github.com/Solizardking/Crust/pull/1455)). That one repeats our 25 programs. This one would be about your own.

1. Bring a small program that is yours and open source.
2. Write one rule in it that matters, in one sentence and in Crust.
3. Run the prover and keep the receipt, also if it fails. A rule that turns out false is a good result.
4. Ask a second developer to repeat it on their own machine, and name them if they agree.

What we would show: the source, the exact rule, the hash of the bytes, who repeated it, and what nobody checked. What we
would not show: a score, a rank, or the word "safe".

If you find something that could hurt people who use a real program, do not post it. Write to its maintainers in private.
