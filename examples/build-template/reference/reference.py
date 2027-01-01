"""BUILD-TEMPLATE-PLACEHOLDER — independent reference skeleton.

Replace this skeleton with a from-scratch implementation of your
example's rules, in plain Python, with the same refusal order as your
.crust program. It must import nothing from Crust and read no Crust
source: the replay is only independent if this file stands on its own.

The harness (../replay.py) drives the reference through exactly four
functions:

    new_state(case) -> state
        Build the initial state from one cases.json case dict.
    apply_step(state, step) -> str | None
        Apply one step dict; return the refusal code (e.g.
        "hold:exceeds_available") if the step is refused — leaving the
        state untouched — or None if it is accepted.
    snapshot(state) -> dict
        The JSON-serializable fields recorded for every step in
        expected_results.json (the counters a reader checks by hand).
    invariants(state) -> dict[str, bool]
        The program's stated rules, as checks on the reference state.
        The harness requires every one to hold after every step.

Refusal codes are part of the pinned evidence: name them
"<instruction>:<reason>", exactly as the worked example in the README
(PR #890, examples/ticket-reservation/reference/ticket_ref.py) does.

Fictional data only. No money, keys, signing or network access.
"""


class Refused(Exception):
    """Raise inside an operation to refuse a step with a code."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class State:
    def __init__(self, case):
        # BUILD-TEMPLATE-PLACEHOLDER: build your state from the case
        # dict (owner, capacity, ...) here.
        raise NotImplementedError("instantiate new_state/State")


def new_state(case):
    return State(case)


def apply_step(state, step):
    # BUILD-TEMPLATE-PLACEHOLDER: dispatch on step["op"] to your
    # operations, catching Refused into its code, as ticket_ref.py does.
    raise NotImplementedError("instantiate apply_step")


def snapshot(state):
    # BUILD-TEMPLATE-PLACEHOLDER: return the recorded counter fields.
    raise NotImplementedError("instantiate snapshot")


def invariants(state):
    # BUILD-TEMPLATE-PLACEHOLDER: return your stated rules as booleans.
    raise NotImplementedError("instantiate invariants")
