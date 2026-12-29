"""Independent bounded runtime configuration arithmetic.

No network, transactions, consensus or bank hash: compare ordinary epoch
schedule and rent-exemption calculations with pinned Solders.
"""
from dataclasses import dataclass
import json

@dataclass(frozen=True)
class RuntimeConfig:
    slots_per_epoch: int
    lamports_per_byte: int

    def epoch_position(self, slot):
        if slot < 0 or self.slots_per_epoch <= 0:
            raise ValueError("invalid local schedule")
        return divmod(slot, self.slots_per_epoch)

    def epoch_start(self, epoch):
        if epoch < 0 or self.slots_per_epoch <= 0:
            raise ValueError("invalid local epoch")
        return epoch * self.slots_per_epoch

    def rent_minimum(self, data_len):
        if data_len < 0 or self.lamports_per_byte <= 0:
            raise ValueError("invalid local rent configuration")
        # Bounded 1.0 exemption threshold, 128-byte storage overhead.
        return (128 + data_len) * self.lamports_per_byte

def replay():
    from solders.epoch_schedule import EpochSchedule
    from solders.rent import Rent
    epoch_checks = rent_checks = 0
    for slots in (1024, 4096, 432000):
        cfg = RuntimeConfig(slots, 6960)
        reference = EpochSchedule.custom(slots, slots, False)
        for epoch in range(40):
            if cfg.epoch_start(epoch) != reference.get_first_slot_in_epoch(epoch):
                raise AssertionError("epoch start differs")
            epoch_checks += 1
            for offset in (0, 1, slots // 2, slots - 1):
                slot = cfg.epoch_start(epoch) + offset
                if cfg.epoch_position(slot) != reference.get_epoch_and_slot_index(slot):
                    raise AssertionError("epoch position differs")
                epoch_checks += 1
    for rate in (2575, 6960, 10000):
        cfg = RuntimeConfig(432000, rate)
        reference = Rent(rate, 1.0, 50)
        for size in range(0, 4097, 32):
            if cfg.rent_minimum(size) != reference.minimum_balance(size):
                raise AssertionError("rent minimum differs")
            rent_checks += 1
    return {"schema":"crust/cv15/independent-runtime-config/v1",
            "epoch_checks":epoch_checks,"rent_checks":rent_checks,
            "reference":"Solders","warmup":False,"exemption_threshold":1.0,
            "bank_hash_parity":False,"voting":False}
if __name__ == "__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
