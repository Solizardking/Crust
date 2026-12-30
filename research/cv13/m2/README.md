# CV-13 M2: first nonempty local Agave fixture

The owner used their disposable loopback Agave 4.5.2 test node to request one
local-only faucet transfer. The attached `getBlock` and `getTransaction`
exports from finalized slot 754 were provided by the owner. The public fixture
retains only a minimal projection of instruction metadata, balances and source
capture SHA-256 hashes; addresses and signatures are omitted. Original captures
remain with the owner. The attached block and transaction were cross-checked
locally before projection; hashes must be confirmed against owner originals.
This is not external chain authentication.

The fixed fixture decoder observes the single ordinary System Program transfer
instruction and three pre/post balance values. The interpreted Crust arithmetic
and generated Python independently calculate the same post balances, including
fee deduction. The reported 150 CU is Agave's recorded transaction consumption,
not a new measurement of Crust. No network, signing, transaction construction,
execution, signature checks, generalized parser, fees distribution, bank state,
or consensus are implemented. No real funds. This is a scoped arithmetic
projection of a single observed nonempty block.

    python3.12 -B -m unittest research.cv13.m2.test_replay -q
    python3.12 -B -m research.cv13.m2.replay

Compare stdout with receipt.json. Native host comparison and persistent state
integration for ordinary local captures remain future work.
