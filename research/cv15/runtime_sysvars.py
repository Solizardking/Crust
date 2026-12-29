"""Read-only runtime sysvar observation and documented layout parity.

This checks local LiteSVM account bytes against its typed getters. It is not
independent Agave state execution or a Solana bank-hash implementation.
"""
import json
import struct
from solders import sysvar
from solders.litesvm import LiteSVM

SYSVAR_OWNER = "Sysvar1111111111111111111111111111111111111"
SPECS = (
    ("clock", sysvar.CLOCK, "<QqQQq",
     ("slot", "epoch_start_timestamp", "epoch", "leader_schedule_epoch", "unix_timestamp")),
    ("rent", sysvar.RENT, "<QdB",
     ("lamports_per_byte", "exemption_threshold", "burn_percent")),
    ("epoch_schedule", sysvar.EPOCH_SCHEDULE, "<QQ?QQ",
     ("slots_per_epoch", "leader_schedule_slot_offset", "warmup", "first_normal_epoch", "first_normal_slot")),
)

def decode(raw, fmt, fields):
    return dict(zip(fields, struct.unpack(fmt, raw), strict=True))

def replay():
    vm = LiteSVM()
    observations = []
    for name, address, fmt, fields in SPECS:
        account = vm.get_account(address)
        if account is None or str(account.owner) != SYSVAR_OWNER or account.executable:
            raise AssertionError("expected runtime-owned sysvar account")
        values = decode(bytes(account.data), fmt, fields)
        reference = getattr(vm, "get_" + name)()
        for field, expected in values.items():
            observed = getattr(reference, field)
            if field == "exemption_threshold" and isinstance(observed, (list, tuple, bytes)):
                observed = struct.unpack("<d", bytes(observed))[0]
            if expected != observed:
                raise AssertionError("typed sysvar field mismatch: " + field)
        observations.append({"name": name, "bytes": len(account.data),
                             "fields": len(fields), "runtime_owner_match": True})
    return {"schema": "crust/cv15/sysvar-layout-observation/v1",
            "accounts": observations, "typed_field_matches": sum(a["fields"] for a in observations),
            "reference": "LiteSVM", "independent_runtime_execution": False,
            "agave_bank_hash_parity": False, "voting": False}

if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))
