# M19: standalone synthetic price-policy record

Original Crust teaching program; no authenticated provider or market integration. The label and clock inputs are caller-supplied and not a trust boundary. It is not a price oracle or production program. The state tracks a configured fictional label, strictly increasing observation time and an E6 scaled value. Bounded ordinary arithmetic guards cover age, magnitude and confidence; the proof is scoped to the source rules and the exact bytecode verifier.

The local compiler/prover checkout is the prior M3 baseline (Crust 51cc5d198bd567d684ab4f23488f94421ef79a0d, compiler tree 4467c37ea2eedf34245cd89f1fc4f0cf65f2201b, verify tree 31115ff4e04bb1af6029fb68536be0600a21b3b6). Run from that pinned checkout with the listed Z3 and Solders versions and this folder available:

    PYTHONPATH=. python /path/to/m19/replay.py

14/14 named rules proved; compiled-byte checker 48 paths, 585 queries. The exact 1,288-byte ELF was locally simulated on 256 ordinary fictional observations: all expected post-state bytes matched, 84 CU each, input state unchanged. Two receipt runs byte-identical. The Lean model from M18 is separate; the current work does not prove correspondence between that Lean model and this ELF, runtime source authentication, trusted clock, production assurance, or persistence. No real prices, credentials, funds, network or deployment.
