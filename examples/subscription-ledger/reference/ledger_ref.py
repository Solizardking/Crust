"""Independent integer reference for BUILD-04 subscription usage ledger.

Imports no Crust code. Pure plain-Python u64 integer semantics matching the
specification of examples/programs/subscription_ledger.crust. Every refusal
returns an explicit refusal string and leaves all ledger fields unchanged.
"""

U64_MAX = (1 << 64) - 1


def is_u64(value):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= U64_MAX


class SubscriptionLedger:
    def __init__(self, owner, quota):
        if not is_u64(quota):
            raise ValueError("quota must fit u64")
        self.owner = owner
        self.epoch = 0
        self.quota = quota
        self.used = 0
        self.active = 1

    def snapshot(self):
        return (self.owner, self.epoch, self.quota, self.used, self.active)

    def invariants(self):
        return {
            "used_le_quota": self.used <= self.quota,
            "active_bool": self.active in (0, 1),
            "u64_bounds": all(is_u64(v) for v in (self.epoch, self.quota, self.used, self.active)),
        }

    def record_usage(self, signer, units):
        if signer != self.owner:
            return "record_usage:not_owner"
        if self.active != 1:
            return "record_usage:inactive"
        if not is_u64(units) or units == 0:
            return "record_usage:zero_or_invalid_units"
        if units > self.quota - self.used:
            return "record_usage:exceeds_quota"
        self.used += units
        return None

    def rollover_epoch(self, signer, new_quota):
        if signer != self.owner:
            return "rollover_epoch:not_owner"
        if self.active != 1:
            return "rollover_epoch:inactive"
        if not is_u64(new_quota):
            return "rollover_epoch:invalid_quota"
        if self.epoch == U64_MAX:
            return "rollover_epoch:epoch_overflow"
        self.epoch += 1
        self.used = 0
        self.quota = new_quota
        return None

    def set_quota(self, signer, new_quota):
        if signer != self.owner:
            return "set_quota:not_owner"
        if not is_u64(new_quota):
            return "set_quota:invalid_quota"
        if new_quota < self.used:
            return "set_quota:below_used"
        self.quota = new_quota
        return None

    def set_active(self, signer, active):
        if signer != self.owner:
            return "set_active:not_owner"
        if active not in (0, 1):
            return "set_active:invalid_active"
        self.active = active
        return None


def apply_step(ledger, step):
    op = step["op"]
    signer = step["signer"]
    if op == "record_usage":
        return ledger.record_usage(signer, step["units"])
    if op == "rollover_epoch":
        return ledger.rollover_epoch(signer, step["new_quota"])
    if op == "set_quota":
        return ledger.set_quota(signer, step["new_quota"])
    if op == "set_active":
        return ledger.set_active(signer, step["active"])
    raise ValueError(f"unknown op: {op}")
