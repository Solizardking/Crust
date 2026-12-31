"""Checks aggregated BLS signatures of validators: BLS12-381 with keys in G1 and signatures in G2, in plain integers.

Only for checking public data; nothing here runs in constant time, and nothing signs. The curve, the pairing and the encoding are those of
draft-irtf-cfrg-pairing-friendly-curves and draft-irtf-cfrg-bls-signature-05, and the hash is BLS12381G2_XMD:SHA-256_SSWU_RO of RFC 9380.
"""
import functools
import hashlib

P = 0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaab
R = 0x73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001
X = 0xd201000000010000                                      #: the parameter of the curve, without its minus
G1 = (0x17f1d3a73197d7942695638c4fa9ac0fc3688c4f9774b905a14e3a3f171bac586c55e83ff97a1aeffb3af00adb22c6bb,
      0x08b3f481e3aaa0f1a09e30ed741d8ae4fcf5e095d5d00af600db18cb2c04b3edd03cc744a2888ae40caa232946c5e7e1)
COFACTOR = 0xbc69f08f2ee75b3584c6a0ea91b352888e2a8e9145ad7689986ff031508ffe1329c2f178731db956d82bf015d1212b02ec0ec69d7477c1ae954cbc06689f6a359894c0adebbf6b4e8020005aaa95551
DST = b"BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_POP_"
HALF = (P - 1) // 2
#: the numbers of the isogeny (RFC 9380, appendix E.3), the lowest power first; the two rows below a fraction have a 1 for the highest power
ISOGENY = (
    ((0x5c759507e8e333ebb5b7a9a47d7ed8532c52d39fd3a042a88b58423c50ae15d5c2638e343d9c71c6238aaaaaaaa97d6,
      0x5c759507e8e333ebb5b7a9a47d7ed8532c52d39fd3a042a88b58423c50ae15d5c2638e343d9c71c6238aaaaaaaa97d6),
     (0x0,
      0x11560bf17baa99bc32126fced787c88f984f87adf7ae0c7f9a208c6b4f20a4181472aaa9cb8d555526a9ffffffffc71a),
     (0x11560bf17baa99bc32126fced787c88f984f87adf7ae0c7f9a208c6b4f20a4181472aaa9cb8d555526a9ffffffffc71e,
      0x8ab05f8bdd54cde190937e76bc3e447cc27c3d6fbd7063fcd104635a790520c0a395554e5c6aaaa9354ffffffffe38d),
     (0x171d6541fa38ccfaed6dea691f5fb614cb14b4e7f4e810aa22d6108f142b85757098e38d0f671c7188e2aaaaaaaa5ed1,
      0x0)),
    ((0x0,
      0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaa63),
     (0xc,
      0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaa9f)),
    ((0x1530477c7ab4113b59a4c18b076d11930f7da5d4a07f649bf54439d87d27e500fc8c25ebf8c92f6812cfc71c71c6d706,
      0x1530477c7ab4113b59a4c18b076d11930f7da5d4a07f649bf54439d87d27e500fc8c25ebf8c92f6812cfc71c71c6d706),
     (0x0,
      0x5c759507e8e333ebb5b7a9a47d7ed8532c52d39fd3a042a88b58423c50ae15d5c2638e343d9c71c6238aaaaaaaa97be),
     (0x11560bf17baa99bc32126fced787c88f984f87adf7ae0c7f9a208c6b4f20a4181472aaa9cb8d555526a9ffffffffc71c,
      0x8ab05f8bdd54cde190937e76bc3e447cc27c3d6fbd7063fcd104635a790520c0a395554e5c6aaaa9354ffffffffe38f),
     (0x124c9ad43b6cf79bfbf7043de3811ad0761b0f37a1e26286b0e977c69aa274524e79097a56dc4bd9e1b371c71c718b10,
      0x0)),
    ((0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffa8fb,
      0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffa8fb),
     (0x0,
      0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffa9d3),
     (0x12,
      0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaa99)),
)


class Wrong(Exception):
    """Bytes that are not a point of the right group."""


# ---- numbers with two parts, a + b·u with u² = -1

def add(a, b):
    return (a[0] + b[0]) % P, (a[1] + b[1]) % P


def sub(a, b):
    return (a[0] - b[0]) % P, (a[1] - b[1]) % P


def mul(a, b):
    return (a[0] * b[0] - a[1] * b[1]) % P, (a[0] * b[1] + a[1] * b[0]) % P


def times(a, n):
    return a[0] * n % P, a[1] * n % P


def inverse(a):
    n = pow(a[0] * a[0] + a[1] * a[1], -1, P)
    return a[0] * n % P, -a[1] * n % P


def power(a, n):
    found = (1, 0)
    while n:
        if n & 1:
            found = mul(found, a)
        a, n = mul(a, a), n >> 1
    return found


def root(a):
    """A square root, or None. P is 3 modulo 4 (RFC 9380, appendix I.2 has the same steps)."""
    first = power(a, (P - 3) // 4)
    candidate = mul(first, a)
    square = mul(first, candidate)
    if square == (P - 1, 0):
        found = (-candidate[1] % P, candidate[0])
    else:
        found = mul(power(add((1, 0), square), HALF), candidate)
    return found if mul(found, found) == a else None


# ---- points (x, y), or None for the one at infinity; the first group has whole numbers, the second one those with two parts

def add1(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0]:
        if (a[1] + b[1]) % P == 0:
            return None
        slope = 3 * a[0] * a[0] * pow(2 * a[1], -1, P) % P
    else:
        slope = (b[1] - a[1]) * pow(b[0] - a[0], -1, P) % P
    x = (slope * slope - a[0] - b[0]) % P
    return x, (slope * (a[0] - x) - a[1]) % P


def _slope2(a, b):
    if a == b:
        return mul(times(mul(a[0], a[0]), 3), inverse(times(a[1], 2)))
    return mul(sub(b[1], a[1]), inverse(sub(b[0], a[0])))


def _next2(a, b, slope):
    x = sub(sub(mul(slope, slope), a[0]), b[0])
    return x, sub(mul(slope, sub(a[0], x)), a[1])


def add2(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0] and a[1] != b[1]:
        return None
    return _next2(a, b, _slope2(a, b))


def multiply(point, n, plus):
    found = None
    while n:
        if n & 1:
            found = plus(found, point)
        point, n = plus(point, point), n >> 1
    return found


def _open(raw, size):
    if len(raw) != size or raw[0] >> 6 != 2:                # compressed, and not the point at infinity
        raise Wrong("another encoding")
    parts = [int.from_bytes(raw[n:n + 48], "big") for n in range(0, size, 48)]
    parts[0] &= (1 << 381) - 1
    if max(parts) >= P:
        raise Wrong("a number that is too large")
    return parts, bool(raw[0] & 32)


@functools.lru_cache(maxsize=None)
def key(raw):
    """The public key in 48 bytes, once it is known to be in the group of order R."""
    (x,), large = _open(raw, 48)
    y = pow(x * x * x + 4, (P + 1) // 4, P)
    if y * y % P != (x * x * x + 4) % P:
        raise Wrong("no point of the curve")
    point = x, y if (y > HALF) == large else P - y
    if multiply(point, R, add1) is not None:
        raise Wrong("a point of another group")
    return point


def signature(raw):
    """The signature in 96 bytes, once it is known to be in the group of order R."""
    (high, low), large = _open(raw, 96)
    x = low, high
    y = root(add(mul(mul(x, x), x), (4, 4)))
    if y is None:
        raise Wrong("no point of the curve")
    if (y[1] > HALF if y[1] else y[0] > HALF) != large:
        y = -y[0] % P, -y[1] % P
    if multiply((x, y), R, add2) is not None:
        raise Wrong("a point of another group")
    return x, y


# ---- the pairing. A number of twelve parts is six of two parts, for the powers of w, where w⁶ = 1 + u

def _mul12(a, b):
    real, other = [0] * 11, [0] * 11
    for i, (x, y) in a:
        for j, (s, t) in enumerate(b):
            real[i + j] += x * s - y * t
            other[i + j] += x * t + y * s
    for n in range(6, 11):
        real[n - 6] += real[n] - other[n]
        other[n - 6] += real[n] + other[n]
    return [(real[n] % P, other[n] % P) for n in range(6)]


def mul12(a, b):
    return _mul12(tuple(enumerate(a)), b)


ONE = [(1, 0)] + [(0, 0)] * 5


def _pow12(a, n):
    found = a
    for bit in bin(n)[3:]:
        found = mul12(found, found)
        if bit == "1":
            found = mul12(found, a)
    return found


GAMMA = power((1, 1), (P * P - 1) // 6)[0]                  #: w^(P² - 1), a whole number


def _frobenius2(a):
    """a^(P²)"""
    return [times(x, pow(GAMMA, n, P)) for n, x in enumerate(a)]


def _flip(a):
    """a^(P⁶)"""
    return [x if n % 2 == 0 else (-x[0] % P, -x[1] % P) for n, x in enumerate(a)]


def paired(pairs):
    """Whether the product of the pairings of all (point of G1, point of G2) is one."""
    total, places = ONE, [q for _, q in pairs]
    def step(others):
        nonlocal total
        for n, (at, other) in enumerate(zip(places, others)):
            slope, (x, y) = _slope2(at, other), pairs[n][0]
            line = (0, sub(mul(slope, at[0]), at[1])), (2, times(slope, -x)), (3, (y, 0))
            total = _mul12(line, total)
            places[n] = _next2(at, other, slope)
    for bit in bin(X)[3:]:
        total = mul12(total, total)
        step(list(places))
        if bit == "1":
            step([q for _, q in pairs])
    # total^((P¹² - 1) / R) is one exactly when flip(total)^E and total^E are the same, with E = (P² + 1)(P⁴ - P² + 1) / R
    def last(a):
        return _pow12(mul12(_frobenius2(a), a), (P**4 - P**2 + 1) // R)
    return any(x != (0, 0) for x in total) and last(_flip(total)) == last(total)


# ---- a message as a point of the second group

def _expand(message, size):
    size_, dst = size.to_bytes(2, "big"), DST + bytes([len(DST)])
    first = hashlib.sha256(bytes(64) + message + size_ + b"\0" + dst).digest()
    blocks = [hashlib.sha256(first + b"\1" + dst).digest()]
    while 32 * len(blocks) < size:
        mixed = bytes(a ^ b for a, b in zip(first, blocks[-1]))
        blocks.append(hashlib.sha256(mixed + bytes([len(blocks) + 1]) + dst).digest())
    return b"".join(blocks)[:size]


def _sign(a):
    return a[0] & 1 or (a[0] == 0 and a[1] & 1)


def _map(u):
    """The simplified map of Shallue, van de Woestijne and Ulas to y² = x³ + 240u·x + 1012(1 + u), and then the isogeny to the curve."""
    a, b, z = (0, 240), (1012, 1012), (P - 2, P - 1)
    first = mul(z, mul(u, u))
    below = add(mul(first, first), first)
    x = mul(b, inverse(mul(z, a))) if below == (0, 0) else mul(mul(times(b, -1), inverse(a)), add((1, 0), inverse(below)))
    y = root(add(mul(add(mul(x, x), a), x), b))
    if y is None:
        x = mul(first, x)
        y = root(add(mul(add(mul(x, x), a), x), b))
    if _sign(y) != _sign(u):
        y = -y[0] % P, -y[1] % P
    def value(row, lead):
        found = lead
        for c in reversed(row):
            found = add(mul(found, x), c)
        return found
    x_over, x_under, y_over, y_under = (value(row, (int(n % 2), 0)) for n, row in enumerate(ISOGENY))
    return mul(x_over, inverse(x_under)), mul(y, mul(y_over, inverse(y_under)))


def message_point(message):
    raw = _expand(message, 256)
    parts = [int.from_bytes(raw[n:n + 64], "big") % P for n in range(0, 256, 64)]
    return multiply(add2(_map((parts[0], parts[1])), _map((parts[2], parts[3]))), COFACTOR, add2)


def verify(keys, message, raw):
    """Whether ``raw`` is the sum of the signatures of all ``keys`` (48 bytes each) for ``message``."""
    total = None
    for k in keys:
        total = add1(total, key(k))
    if total is None:
        return False
    return paired([(total, message_point(message)), ((G1[0], P - G1[1]), signature(raw))])
