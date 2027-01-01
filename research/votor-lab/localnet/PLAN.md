# Next gate: real validators on one machine

**Not started. It waits for the owner's explicit yes**, because these validators sign votes, even though the keys are made for the test and thrown away.

Agave has its own tests for this in `local-cluster/tests/local_cluster.rs`. They start several real validators inside one process, with fresh keys and a made-up genesis, on 127.0.0.1.

| Test | Shows |
|---|---|
| `test_alpenglow_4` | Four validators make roots together |
| `test_alpenglow_4_1_offline` | They still do with one off: the slow path |
| `test_cluster_partition_1_1_1_alpenglow` | A three-way partition heals |
| `test_restart_node_alpenglow` | A node comes back |
| `test_alpenglow_imbalanced_stakes_catchup` | A small node falls behind and catches up |
| `test_alpenglow_basic_equivocation` | A double-voting node |

**Isolation.** The commands run in a new network namespace that has only a loopback device. A process there can't reach any network, whatever it is told. No existing key, ledger or config is read.

**What we would record.** Agave's log of each vote and certificate, turned into the trace format of this lab, so that the same proved checker judges real validators. That turns "the lab retells Agave" into a comparison. The converter doesn't exist yet.

**Pass:** all six tests pass, every trace is accepted, and no difference is unexplained. **Stop and report** at the first refused vote.

`python3 localnet/dry_run.py --agave PATH` checks the machine and prints the commands. It can't start anything.

Building needs roughly 30 GB of disk and 16 GB of memory. That's an estimate, and nobody has tried it here.
