"""The scenarios of the lab. Each one is a made-up network; `seed` changes every delay, loss and order in it."""
EVEN8, EVEN5 = [100] * 8, [20] * 5
MIXED = [300, 170, 140, 120, 100, 80, 60, 30]


def down(node, start=0, end=None, **more):
    return {"node": node, "from_ms": start, "to_ms": end, **more}


# name -> (what it exercises, settings, what must be true of the report and the checked trace)
SCENARIOS = {
    "fast": ("Every node is there", {"stakes": [EVEN8]}, {"fast": True, "no_skips": True}),
    "uneven-stake": ("Unequal stakes", {"stakes": [MIXED]}, {"fast": True}),
    "slow": ("30% of the stake is off, so only the 60% path is left", {"stakes": [[100] * 10], "down": [down(8), down(9), down(7)]},
             {"slow_only": True, "skips": True}),
    "silent-leader": ("One leader never sends a block", {"stakes": [EVEN8], "silent_leaders": [2]}, {"skips": True, "progress": True}),
    "late-blocks": ("Some blocks come 0.9 s late, so nodes split between notarize and skip",
                    {"stakes": [EVEN8], "late_block_percent": 45, "late_block_ms": 900}, {"fallback": True, "progress": True}),
    "bad-messages": ("8% of the messages are lost, 20% come twice, and delays of 5 to 350 ms change their order",
                     {"stakes": [EVEN8], "loss_percent": 8, "repeat_percent": 20, "delay_min_ms": 5, "delay_max_ms": 350}, {"progress": True}),
    "partition": ("Two halves can't talk for 8 seconds", {"stakes": [EVEN8], "until_ms": 60000,
                  "partitions": [{"from_ms": 4000, "to_ms": 12000, "side": [0, 1, 2, 3]}]}, {"progress": True, "after": 14000}),
    "restart": ("Three nodes crash and come back with their saved history", {"stakes": [EVEN8], "until_ms": 40000,
                "down": [down(1, 3000, 6000), down(4, 9000, 9500), down(6, 15000, 21000)]}, {"progress": True, "after": 22000, "restarts": 3}),
    "restart-all": ("Every node crashes at once and comes back", {"stakes": [EVEN5], "until_ms": 60000,
                    "down": [down(i, 5000 + 7 * i, 8000 + 90 * i) for i in range(5)]}, {"progress": True, "after": 20000, "restarts": 5}),
    "epoch": ("The stakes change at a window boundary, twice", {"stakes": [MIXED] * 3 + [MIXED[::-1]] * 3 + [EVEN8]}, {"fast": True}),
    "too-little-stake": ("45% of the stake is off for 15 seconds: nothing may finalize until it returns",
                         {"stakes": [[110] * 5 + [90] * 5], "until_ms": 45000, "down": [down(i, 4000, 19000) for i in range(5, 10)]},
                         {"quiet": (5000, 19000), "progress": True, "after": 30000}),
    "faulty": ("18% of the stake signs both ways and leads with two chains", {"stakes": [[180] + [82] * 10], "faulty": [0], "until_ms": 40000}, {"progress": True, "faulty": True}),
    "everything": ("Loss, repeats, late blocks, a partition, a restart and 15% faulty stake together",
                   {"stakes": [[150] + [85] * 10], "faulty": [0], "loss_percent": 4, "repeat_percent": 10, "delay_min_ms": 5, "delay_max_ms": 200,
                    "late_block_percent": 8, "late_block_ms": 900, "until_ms": 70000,
                    "partitions": [{"from_ms": 9000, "to_ms": 15000, "side": [0, 1, 2, 3, 4]}], "down": [down(5, 20000, 26000)]},
                   {"progress": True, "after": 28000, "faulty": True, "restarts": 1}),
}

# Runs that must go wrong, and how.
CONTROLS = {
    "lost-history": ("A node comes back without its saved votes: the checker must refuse its double vote",
                     {"stakes": [EVEN8], "late_block_percent": 45, "late_block_ms": 900, "until_ms": 15000,
                      "down": [down(1, 3000, 5000, lose_history=True)]}, {"verdict": "refused"}),
    "faulty-20": ("Exactly 20% faulty stake: the theorem's premise is false, and the checker must say so",
                  {"stakes": [EVEN5], "faulty": [0], "until_ms": 15000}, {"verdict": "accepted", "under_20_percent_faulty": False}),
    "faulty-40": ("40% faulty stake: final blocks end up on two chains",
                  {"stakes": [EVEN5], "faulty": [0, 1], "until_ms": 15000},
                  {"verdict": "accepted", "under_20_percent_faulty": False, "one_chain": False}),
}
