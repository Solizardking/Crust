"""What the account should hold after one settlement. Written from the sentence, and not from the program.

"The size times the change of the index, divided by a fixed number, as a whole number. Never more than the exact amount."

The fixed number is 10^21 here and 10^6 in M38.

It knows nothing about pieces of 32 bits or about the way a loss is rounded. It looks for the largest whole number that is not above the exact fraction, by halving.
"""
from fractions import Fraction

DIVISOR = 10**21


def settle(size, before, now, divisor=DIVISOR):
    exact = Fraction(size) * (Fraction(now) - Fraction(before)) / divisor
    low, high = -(1 << 64), 1 << 64              # low is never above the exact amount, and high always is
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if Fraction(middle) <= exact else (low, middle)
    return low


def as_signed(word):
    """Eight bytes read with a sign: two's complement."""
    return word - (1 << 64) if word >> 63 else word
