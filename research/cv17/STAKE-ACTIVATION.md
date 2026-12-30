# Conservative stake activation sub-lane
Exact parent #1273 d83ce295786b0e71a2620bc2cd8286208eca6dfd.
Uses the pinned solana-stake-interface 5.1.1 source checksum and its
history-free activation branches (bootstrap, before activation, activation
epoch, immediate deactivation, bootstrap at deactivation).
Rejects any warmup or cooldown branch that requires stake history; no
automatic assumption of activation, no feature-policy approximation.
At slots 4 and 72 (epoch 0), the locally represented bootstrap delegation
calculates 999999997717120 effective lamports per snapshot, with no
activating/deactivating amount. It is the same local stake account, not
two votes or two stake holdings. This is the input to a potential local
stake-weight model only, not an authenticated or complete stake set.

    PYTHONPATH=.:sdk/python python -B -m research.cv17.stake_activation
    PYTHONPATH=.:sdk/python python -B -m unittest research.cv17.test_stake_activation research.cv17.test_stake_inventory research.cv17.test_vote_state_inventory

Four new tests pass, plus 3 stake and 4 vote tests (11/11). Includes 5000
synthetic invariant checks and 20 direct boundary cases; not runtime
differential. Receipt regenerates byte-identical
352faa5b968d6905bd15b39f1bb0d2027b36f09bb800f5f1693cfd1116e34ceb.

Follow-up:
- build and run #1273's pinned Rust reference comparator on the Linux lab,
  then extend the reference with Delegation::stake_activating_and_deactivating_v2
  and controlled zero/nonzero epoch history both feature-rate regimes.
- Decode StakeHistory sysvar, establish valid feature state and epoch
  transitions, fully compare effective stake and aggregate vote weights.
- Reconcile all account state and independently authenticate stakes and
  votes before making a consensus decision. No actual voting, signing,
  public cluster connection, or funds. Governance and voting remain NO-GO.
