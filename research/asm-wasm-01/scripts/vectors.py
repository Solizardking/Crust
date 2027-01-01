"""Deterministic boundary and pseudo-random u64 test vectors."""
import random

U64_MAX = (1 << 64) - 1
SEED = 0xA5C31D42E987B60F


def build_vectors():
    fixed = [
        (0, 0, 0),
        (0, 0, 1),
        (0, 1, 0),
        (1, 0, 1),
        (1, 1, 0),
        (1, 1, 1),
        (1, 2, 0),
        (2, 1, 1),
        (2, 1, 0),
        (2, 2, 0),
        (U64_MAX, 0, U64_MAX),
        (U64_MAX, U64_MAX, 0),
        (U64_MAX, 1, U64_MAX - 1),
        (U64_MAX, 1, U64_MAX),
        (U64_MAX, U64_MAX - 1, 1),
        (U64_MAX - 1, U64_MAX, 0),
        (1 << 63, 1 << 63, 0),
        (1 << 63, 1, (1 << 63) - 1),
        ((1 << 63) - 1, 1 << 63, 0),
        (U64_MAX, U64_MAX, U64_MAX),
    ]
    rng = random.Random(SEED)
    random_vectors = [(rng.getrandbits(64), rng.getrandbits(64), rng.getrandbits(64)) for _ in range(8192)]
    return [{"balance": b, "amount": a, "expected": e} for b, a, e in fixed + random_vectors]


PERMUTATIONS = {
    "bae": ("balance", "amount", "expected"),
    "bea": ("balance", "expected", "amount"),
    "abe": ("amount", "balance", "expected"),
    "aeb": ("amount", "expected", "balance"),
    "eba": ("expected", "balance", "amount"),
    "eab": ("expected", "amount", "balance"),
}
