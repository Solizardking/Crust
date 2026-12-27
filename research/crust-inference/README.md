# Crust Inference Engine — M0

New original fictional arithmetic foundation for #878. No existing inference runtime was supplied or imported. References cuda-Crust (upstream-derived NVIDIA CUDA Rust) at 42786cc8aaf83bbaa2dafc9eedb1a82eb366f88e and CUDA-01..04 (#363–366).

`cache_budget.crust` supplies bounded expert-cache byte accounting and a small integer weighted sum. This is not a tensor runtime, model loader, tokenizer, attention implementation or inference engine. CPU host I/O, actual cache eviction and GPU memory adapters are future work. The supplied 30B figures are comparison targets, never Crust results.

Run from the repository root:

```
python3 research/crust-inference/replay.py
```

The ordinary fictional corpus compares against a simple independent integer reference on the Crust interpreter and emitted Python. Current local result: 5,512 cases, 11,024 comparisons, zero mismatches; two deterministic runs emitted matching receipt JSON. CUDA, model inference, Z3 proof, token throughput, and RSS were not run. Next: bounded tensor layout, read-only synthetic expert store, explicit hot-cache accounting, and separately reviewed CPU/CUDA backend interface.
