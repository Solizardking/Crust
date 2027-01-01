# Crust CUA M1 — static task replay and Studio concept

This is an offline follow-up to M0, not a general-purpose agent or browser
driver. It models two fictional panels and a fixed three-step sequence.
The third panel/goal and action code 2 are inert fixtures. No actual control,
network, credentials, model API, screenshots or formal proof execution.

Run from the repository root:

    python3 research/crust-cua/m1/replay.py

The finite corpus has 243 sequences, each with three state comparisons and
one goal comparison, with an independent reference and two compiler backends
(1,944 comparisons). 54 sequences match their reference goal; this is not an
agent success rate because the corpus intentionally includes invalid goals.
Two local runs were byte identical. The compiler is pinned by hash.

Open evidence.html as a static local page to see a Crust Studio-inspired
receipt layout. It has no scripts, forms, network or actions. The values are
the adjacent receipt snapshot; a regression check verifies the critical
numbers and fixture hash match. This is a UI concept, not hosted Studio.

Future: evaluate screenshots in a reviewed isolated fixture environment,
with fixed viewport/fonts and a human-reviewed reference image; report
actual screenshot measurements only when obtained. Then conduct the
upstream license and isolation reviews before considering a real adapter.
