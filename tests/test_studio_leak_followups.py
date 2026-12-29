"""Studio POST scans and hub metadata share leak rules; seed phrases match by content."""
from hashlib import sha256
import json
import unittest

from studio import __main__ as server, hub
from studio.seed_phrase import WORDS, looks_like_seed_phrase

# Published BIP-39 all-zero entropy vectors. They are checksum fixtures, not wallets.
MNEMONIC_12 = "abandon " * 11 + "about"
MNEMONIC_24 = "abandon " * 23 + "art"
# Twelve BIP39 words whose checksum does not match.
INVALID_12 = "abandon " * 12
# Ordinary English. Several words are on the BIP39 list; the run is not a mnemonic.
ORDINARY_ENGLISH = (
    "The studio can check a program and show whether the proof matches the source."
)
# Twelve consecutive BIP39 words that form a readable English fragment and fail the checksum.
ENGLISH_BIP39_RUN = (
    "abandon ability able about above absent absorb abstract absurd abuse access accident"
)


def _mnemonic_from_entropy(entropy: bytes) -> str:
    checksum_bits = len(entropy) * 8 // 32
    digest = sha256(entropy).digest()
    packed = (int.from_bytes(entropy, "big") << checksum_bits) | (
        int.from_bytes(digest, "big") >> (256 - checksum_bits)
    )
    total_bits = len(entropy) * 8 + checksum_bits
    words = []
    for i in range(total_bits // 11):
        shift = total_bits - 11 * (i + 1)
        words.append(WORDS[(packed >> shift) & 0x7FF])
    return " ".join(words)


SYNTHETIC_12 = _mnemonic_from_entropy(bytes(range(16)))
SYNTHETIC_15 = _mnemonic_from_entropy(bytes(range(20)))
SYNTHETIC_18 = _mnemonic_from_entropy(bytes(range(24)))
SYNTHETIC_21 = _mnemonic_from_entropy(bytes(range(28)))
SYNTHETIC_24 = _mnemonic_from_entropy(bytes(range(32)))
# "word" is on the BIP39 list, and twelve copies happen to pass the checksum.
REPEATED_WORD_12 = "word " * 12

# Same accept/refuse cases as PR #799, plus the hub false positives those cases named.
MARKER_CASES = (
    ("task-runner", False),
    ("// risk-free example", False),
    ("echo risk-free", False),
    ("sk-" + "A" * 24, True),
    ("sk-proj-" + "B" * 24, True),
    ("ghp_" + "C" * 36, True),
    ("github_pat_" + "D" * 22, True),
    ("gho_" + "E" * 36, True),
    ("xoxb-" + "1" * 24, True),
    ("Authorization: Bearer " + "F" * 24, True),
    ("-----BEGIN PRIVATE KEY-----", True),
)


def _hub_accepts(text: str) -> bool:
    try:
        hub._reject_leaks(text, "note")
    except hub.HubError:
        return False
    return True


def _studio_accepts(text: str) -> bool:
    try:
        server.refuse_keys({"note": text})
    except ValueError:
        return False
    return True


class SeedPhraseScan(unittest.TestCase):
    def test_checksum_valid_mnemonics_are_refused_in_ordinary_fields(self):
        phrases = (
            MNEMONIC_12, MNEMONIC_24, SYNTHETIC_12, SYNTHETIC_15,
            SYNTHETIC_18, SYNTHETIC_21, SYNTHETIC_24, REPEATED_WORD_12,
        )
        for field in ("note", "source", "name"):
            for phrase in phrases:
                with self.subTest(field=field, words=len(phrase.split())):
                    with self.assertRaises(ValueError) as cm:
                        server.refuse_keys({field: phrase})
                    self.assertRegex(str(cm.exception), "seed phrases")
                    self.assertNotIn(phrase.split()[0] + " " + phrase.split()[1], str(cm.exception))
                    self.assertNotIn(phrase, str(cm.exception))

    def test_mnemonic_embedded_in_a_note_is_refused(self):
        note = "backup copy: " + SYNTHETIC_12
        with self.assertRaises(ValueError) as cm:
            server.refuse_keys({"note": note})
        self.assertNotIn(SYNTHETIC_12, str(cm.exception))

    def test_ordinary_english_and_invalid_checksums_are_accepted(self):
        for text in (ORDINARY_ENGLISH, INVALID_12, ENGLISH_BIP39_RUN, "word " * 11, "task-runner"):
            with self.subTest(text=text[:24]):
                self.assertFalse(looks_like_seed_phrase(text))
                server.refuse_keys({"note": text, "source": text, "name": "hello"})

    def test_secret_field_names_still_refuse_without_a_valid_mnemonic(self):
        with self.assertRaises(ValueError):
            server.refuse_keys({"mnemonic": "word " * 12})
        with self.assertRaises(ValueError):
            server.refuse_keys({"seed_phrase": "not a real phrase"})


class SharedMarkerScan(unittest.TestCase):
    def test_studio_and_hub_share_the_same_marker_cases(self):
        for text, refuse in MARKER_CASES:
            with self.subTest(text=text[:24], refuse=refuse):
                self.assertEqual(_studio_accepts(text), not refuse)
                self.assertEqual(_hub_accepts(text), not refuse)
                if refuse:
                    with self.assertRaises(ValueError) as studio_err:
                        server.refuse_keys({"source": text})
                    self.assertNotIn(text, str(studio_err.exception))
                    with self.assertRaises(hub.HubError) as hub_err:
                        hub._reject_leaks(text, "description")
                    self.assertNotIn(text, str(hub_err.exception))

    def test_hub_still_refuses_absolute_paths_as_substrings(self):
        with self.assertRaises(hub.HubError):
            hub._reject_leaks("built in /Users/dev/crust", "description")
        hub._reject_leaks("risk-free path notes", "description")


class ExistingKeyRefusals(unittest.TestCase):
    def test_ed25519_shapes_are_still_refused(self):
        key64 = [7] * 64
        key32 = [7] * 32
        for body in (
            {"list": key32},
            {"list": key64},
            {"note": json.dumps(key64)},
            {"note": "11" * 64},
            {"secret_key": "abc"},
            {"private_key": "abc"},
        ):
            with self.subTest(body=list(body)):
                with self.assertRaises(ValueError):
                    server.refuse_keys(body)

    def test_documented_public_material_is_not_treated_as_a_pq_secret(self):
        # crustcli/pq.py records ML-DSA-44 public key 1312 and signature 2420.
        # Those lengths are public values, not secret-key sizes.
        server.refuse_keys({"note": "ab" * 1312})
        server.refuse_keys({"blob": [1] * 1312})
        server.refuse_keys({"blob": [2] * 2420})
        server.refuse_keys({"note": "cd" * 32})


if __name__ == "__main__":
    unittest.main()
