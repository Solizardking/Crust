# PORT-01 M2a: source-shaped bounded raw text logging preview

This separate experimental lowering reads a **bounded no-account** ordinary
instruction payload and logs the caller-supplied text rather than a source
literal. It parses and type-checks a Crust length predicate and admits only
that explicit source shape. It is not the general Crust compiler, and it
is not the upstream SPL Memo ABI. The runtime supplies the log operation.

Eight ordinary text fixtures (including Unicode) passed independent expected
log comparisons in local LiteSVM 0.29.0. The 208-byte artifact consumed 109 CU
per fixture. No adversarial or deployed target testing, formal proof, full UTF-8
stream validation claim, account iteration, signer address logging, exact
upstream errors or complete compatibility claim. Empty and larger memos are
outside this experimental subset. No public-network deployment.

From repository root with the existing Solders replay environment:

    PYTHONPATH=. python3 -B -m research.ports.memo.m2.replay

Compare stdout to the committed receipt. The implementation is a research
source-shape emitter, not an integrated CLI target. Next: integrate a generic
instruction-byte capability into the compiler grammar and native lowering,
then independently review signer and log support and full ABI parity.
