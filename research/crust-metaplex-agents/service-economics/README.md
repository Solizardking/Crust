# Fictional service economics P0

Independent, local research for #585 and #592. The public Revelation site reports
28 scoped Lean theorems and a mainnet RAT-1 upgrade; it also states independent
security review remains outstanding. The existing Crust launchpad research
(`examples/launchpad/README.md`) describes a separate experimental program and
explicitly documents settlement differences. Neither source establishes a verified
Metaplex integration.

This example computes gross credits, expense credits, surplus and shortfall for
fictional fixed-price service jobs. No token, wallet, payment API, real-world price
or chain state is modeled. Inputs are deliberately bounded to one million units
per field. In mathematical integers:

- gross + shortfall = expenses + surplus;
- at least one of surplus and shortfall is zero;
- each amount is at most 10^12 fictional credits.

These properties are checked across the fixture corpus, not formally proved for
all compiled code. The `--target lean` CLI currently rejects this pure-function
source (it requires a contract); no kernel claim is made.

## Reproduce

From the Crust root with Python 3.12.16:

```sh
python3 -m compiler check research/crust-metaplex-agents/service-economics/model.crust
PYTHONPATH=. python3 research/crust-metaplex-agents/service-economics/replay.py
```

Compiler snapshot: 8a4c33706bdf7570876e55c54f2006e7ede643d1.
Two independent runs of the same script produced identical JSON receipts.
1,387 distinct input tuples; 5,548 calls per interpreter/generated Python
backend; zero disagreements with exact integer arithmetic. 24 rejected
out-of-domain calls across both backends. A deliberately incorrect arithmetic
oracle disagreed on 567 fixture inputs. No real payments or deployed code.

Further work: independent review, pinned historical Revelation proof/source
mapping, and reviewer discussion of optional compact metadata receipts with
Metaplex maintainers. Do not infer support for external agent tokens or
production suitability. No partner endorsement, audited settlement or profit
claim.
