# Reproduce

Needs Rust 1.100.1, Lean 4.36.0 and Python 3.12 or newer. About 5 minutes, 2 GB of disk. The run itself takes 45 seconds and needs no network.

```bash
cargo +1.100.1 build --release --locked --manifest-path research/votor-lab/lab/Cargo.toml --target-dir /tmp/votor-lab
```

```bash
cd research/votor-lab/lean && lake build && lake env lean CheckAxioms.lean && cd ../../..
```

```bash
python3 research/votor-lab/qualify.py --lab /tmp/votor-lab/release/crust-votor-lab --checker research/votor-lab/lean/.lake/build/bin/votor-lab-check
```

It ends with `results.json is the same`. Every run is repeated, and the hash of every trace is in `results.json`.

```bash
CRUST_VOTOR_LAB=/tmp/votor-lab/release/crust-votor-lab CRUST_VOTOR_CHECK=research/votor-lab/lean/.lake/build/bin/votor-lab-check python3 -m unittest discover -s research/votor-lab/tests -v
```

To compare the seven files with Agave, clone it at `cc3309b573fc46ea7e5beece3bcfb2b455cf3599` and diff them against the paths in `SOURCE-PINS.json`.

Only run on Linux x86_64 so far.
