# Local scalar build cache preview

```sh
./crust incremental stdlib/amounts.crust --cache-dir .local-cache --out first.py
./crust incremental stdlib/amounts.crust --cache-dir .local-cache --out repeat.py
```

The second build reuses generated Python bytes when the exact source,
compiler hash, schema and target match. Type checking still runs on every
invocation. A changed source or compiler misses; an invalid JSON entry or
mismatched artifact digest triggers a rebuild. Existing output files are
not overwritten.

Use a private, trusted local cache directory; the checksum is not
authentication. Do not import entries from untrusted sources. This is an
opt-in preview for scalar function modules without imports: it does not
implement dependency-graph invalidation, incremental sBPF, or proof
receipt caching. It never substitutes cached data for formal verification.
