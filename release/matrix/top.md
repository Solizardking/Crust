# What is ready, product by product

DAY. **No product may be used with real money, and nothing may vote.** There is no single light for all of it, on purpose.

- **GO** for "try it locally" means that you can repeat it on your machine with made-up data. It does not mean safe.
- **HOLD**: something named below is missing first. The owner decides after that.
- **NO-GO**: do not do it, also not once.

**No product was reviewed as a whole by somebody outside.** Two parts were checked by others, and their rows say who and what. Hosted checks did not run, because the GitHub account is locked over billing. A matching hash says that a receipt is unchanged, not that it is right.

```bash
python3 release/matrix/matrix.py check      # recomputes each sha256 from git; fetches the drafts it needs
```

Four short demos in a row, each from its exact commit, in under a minute. They only read, and use no wallet:

```bash
sh release/matrix/demo.sh /tmp/crust-demo
```

More: [the validator](validator.md) and [the two speedups](speedups/README.md).

This page is written from `matrix.json`. Change that, then run `write`.
