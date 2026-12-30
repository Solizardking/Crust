# CV-11 M0: compiled stock-bin transitions and persistent local replay

Stacked on CV-10 #1061. Fictional warehouse inventory only. A real `.crust`
program is compiled to sBPF, and both the uninterrupted and restarted replay
execute the compiled instructions in an isolated LiteSVM. The CV-10 corpus and
independent arithmetic reference are unchanged. SQLite persists complete bin
account data and state commitment per block; block 50 rehydrates a new VM from
those bytes. An ordinary two-instruction local transaction with an insufficient
inventory request checks that all bin data remains unchanged after rejection.
This checks bin account data only, not fees, complete bank state or signatures.
The generated executable and three written rules are checked by Crust/Z3.

Run with Python and the project's pinned `z3-solver` and `solders` installed:

    PYTHONPATH=.:sdk/python python -B -m unittest research.cv10.test_replay research.cv11.test_replay -q
    PYTHONPATH=.:sdk/python python -B -m research.cv11.replay > /tmp/cv11.json
    cmp research/cv11/receipt.json /tmp/cv11.json

The initial development run used a local compiler snapshot from the typed-array
research lane; replay at the exact PR head is required before acceptance. The
receipt records the generated ELF digest and scoped proof verdict. No native
host consensus, new Lean or Agave reference results, forced process crash,
network, public cluster, keys, real funds, or deployment are claimed. The
remaining milestone is native host state execution with independent Lean and
Agave comparisons, including bounded recovery and whole-bank semantics.
