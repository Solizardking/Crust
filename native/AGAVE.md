# Independent validator replay

Use the official Agave 4.3.2 test validator for your platform.
The supplied macOS CI workflow pins the Apple Silicon archive digest.
The harness starts a new temporary genesis, binds only to localhost,
and checks the loaded executable is byte-for-byte the proven reference.
It submits only unsigned `simulateTransaction` requests to its own
loopback server. There is no sendTransaction path, no imported signing
key, no remote cluster, and no public deployment.

From a checkout with Python and the pinned Solders dependency installed:

```sh
dir=$(mktemp -d)
python3 -m crustcli compile native/examples/checked_debit.crust --target sbpf-canary --out "$dir/checked-debit.so"
python3 -m native.agave_replay --validator "$(command -v solana-test-validator)" --elf "$dir/checked-debit.so" --log-dir "$dir/logs"
```

This exercises 141 vectors against the reference image. A passing result
is evidence about this binary and invocation shape only. It is not a
general proof of the Agave loader, Solana runtime, consensus, or compiler.
The full validator requires platform facilities unavailable in some Linux
sandboxes; report startup failure rather than substituting LiteSVM.
