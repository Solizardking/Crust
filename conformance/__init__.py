"""Offline receipt conformance and prover intake for Crust.

Additive lane: nothing here edits or replaces the core transition in
``core.py``. Fixture receipts, kernel-check evidence and chain anchors are
three separate record types; a fixture receipt is not a kernel proof and
a digest alone is never proof of anything.
"""
