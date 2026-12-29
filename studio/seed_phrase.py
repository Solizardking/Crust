"""Detect BIP39 English mnemonic sentences in ordinary Studio strings.

The English wordlist is the BIP-0039 list (MIT). A match requires a run of
12, 15, 18, 21, or 24 wordlist words whose BIP39 checksum is valid, so
ordinary English is not refused merely for using those words.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re

WORDLIST_PATH = Path(__file__).resolve().parent / "bip39_english.txt"
MNEMONIC_WORD_COUNTS = (12, 15, 18, 21, 24)
_TOKEN_RE = re.compile(r"[A-Za-z]+")


def _load_wordlist() -> tuple[str, ...]:
    words = tuple(
        line.strip()
        for line in WORDLIST_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    if len(words) != 2048 or len(set(words)) != 2048:
        raise RuntimeError("BIP39 English wordlist must contain 2048 unique words.")
    return words


WORDS = _load_wordlist()
INDEX = {word: i for i, word in enumerate(WORDS)}


def _checksum_ok(indices: list[int]) -> bool:
    bit_count = len(indices) * 11
    packed = 0
    for index in indices:
        packed = (packed << 11) | index
    checksum_bits = bit_count // 33
    entropy_bits = bit_count - checksum_bits
    entropy = packed >> checksum_bits
    checksum = packed & ((1 << checksum_bits) - 1)
    digest = sha256(entropy.to_bytes(entropy_bits // 8, "big")).digest()
    expected = int.from_bytes(digest, "big") >> (256 - checksum_bits)
    return checksum == expected


def looks_like_seed_phrase(text: str) -> bool:
    """True when text contains a checksum-valid BIP39 English mnemonic run."""
    tokens = [token.lower() for token in _TOKEN_RE.findall(text)]
    if len(tokens) < MNEMONIC_WORD_COUNTS[0]:
        return False
    for count in MNEMONIC_WORD_COUNTS:
        if len(tokens) < count:
            continue
        for start in range(len(tokens) - count + 1):
            window = tokens[start:start + count]
            try:
                indices = [INDEX[word] for word in window]
            except KeyError:
                continue
            if _checksum_ok(indices):
                return True
    return False
