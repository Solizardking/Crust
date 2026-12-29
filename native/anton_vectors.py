"""Synthetic accounting tuples for both the model and independent LiteSVM."""
import random
MAX = (1 << 64) - 1
FIELDS = ("balance", "amount", "nonce", "expected_nonce", "volume", "count",
          "next_balance", "next_volume", "next_count", "next_nonce")


def oracle(x):
    b, a, n, e, v, c, nb, nv, nc, nn = x
    return (0 < a <= b and n == e and v + a <= MAX and c < MAX and n < MAX
            and nb == b - a and nv == v + a and nc == c + 1 and nn == n + 1)


def sample_vectors():
    cases = [
        (100, 30, 0, 0, 0, 0, 70, 30, 1, 1),
        (MAX, MAX, MAX-1, MAX-1, 0, MAX-1, 0, MAX, MAX, MAX),
        (100, 0, 0, 0, 0, 0, 100, 0, 1, 1),
        (100, 101, 0, 0, 0, 0, MAX, 101, 1, 1),
        (100, 30, 1, 0, 0, 0, 70, 30, 1, 2),
        (100, 30, MAX, MAX, 0, 0, 70, 30, 1, 0),
        (100, 30, 0, 0, MAX, 0, 70, 29, 1, 1),
        (100, 30, 0, 0, 0, MAX, 70, 30, 0, 1),
    ]
    rng = random.Random(316)
    for _ in range(128):
        b = rng.randrange(1, MAX+1)
        a = rng.randrange(1, b+1)
        n, c = rng.randrange(MAX), rng.randrange(MAX)
        v = rng.randrange(MAX - a + 1)
        good = (b, a, n, n, v, c, b-a, v+a, c+1, n+1)
        cases.append(good)
        # Alter each proposed post-state field and the expected nonce.
        for i in (3, 6, 7, 8, 9):
            bad = list(good)
            bad[i] ^= 1
            cases.append(tuple(bad))
    return cases
