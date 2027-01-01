# Proposed SVMN-0336: Can exact quotient/remainder decomposition improve wide fee arithmetic?

Status: local author replay, independent review pending. ID proposed; check current registry before merging.

Question: does splitting a checked floor-product ratio reduce compute units under an identical SVM ABI? See [Crust Math Lab](../../../research/math-lab/README.md) for the arithmetic identity, source pins, commands, assumptions and all results. Two .crust kernels and 12,100 matched paired local cases establish a narrow execution comparison. Wide inputs improve, ordinary inputs and binary size regress. The arithmetic identity is not a Lean proof or executable refinement certificate. No OpenAI algorithm or production change is claimed.

Sources: [baseline](../../../research/math-lab/fee_baseline.crust), [split](../../../research/math-lab/fee_split.crust), [VM replay](../../../research/math-lab/replay.py), [receipt](../../../research/math-lab/receipt.json). No bounty activation or payment claim.

Follow-up: [Math Lab M1](../../../research/math-lab/M1.md) keeps the ordinary path and splits only the slow one, with a Lean proof of the identity and a check of the compiled bytes. [M2](../../../research/math-lab/M2.md) does the same for rounding up and tries it on the real quote and margin programs.
