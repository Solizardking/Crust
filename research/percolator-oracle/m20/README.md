# M20: read-only runtime boundary canary

One fictional fixed-size account, no instruction data, no writable state or external calls except Clock. The native adapter reads the key and owner from SVM account metadata, verifies a fixed fictional data tag, extracts its fictional observation fields and calls sol_get_clock_sysvar. The signed runtime timestamp must be nonnegative. The Crust policy function is lowered using the existing pure spec Kernel. The adapter is hand-written, not derived from the M18 Lean model, and the runtime lazily seeded fixtures do not establish provider authenticity.

Compiler baseline: Crust 5a90d3a2ef8de8114c52ff8b432953680f492bb6, compiler tree ee65774cb05c37dd651089013c96d530db320995. Run from that pinned checkout with Solders 0.29.0:

    PYTHONPATH=. python /path/to/m20/replay.py

The resulting 1,208-byte ELF read-only simulation matched 128 ordinary synthetic observations, 245 CU each, with unchanged account state. Identical synthetic bytes were accepted at the 30-second runtime age boundary and refused at 31 seconds. Two independent executions of this receipt script on the same host returned identical bytes (not independent reviewer or second host). No caller-supplied identity or clock parameters are present. No exact-byte proof of the adapter, provider trust, actual receiver ABI correspondence, real data, Percolator integration or deployment is claimed. The actual receiver and a trusted posted observation must be qualified separately before any real feed can be consumed.
