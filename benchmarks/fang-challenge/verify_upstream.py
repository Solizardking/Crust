"""Verify a local upstream checkout and prepared corpus; never run upstream code."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

PIN_PATH = Path(__file__).with_name("upstream.json")
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
ROW_RE = re.compile(r"([0-9]+) ([1-9A-HJ-NP-Za-km-z]+) ([0-9]+)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_blob(data, expected):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest() == expected


def decode_base58(s):
    n = 0
    for ch in s:
        n = n*58 + BASE58.index(ch)
    return b"\0"*(len(s)-len(s.lstrip("1"))) + n.to_bytes((n.bit_length()+7)//8, "big")


def hash_rows(data, expected_count):
    rows = []
    for line in data.decode("ascii").splitlines():
        m = ROW_RE.fullmatch(line)
        require(m is not None, "malformed state hash / CU row")
        slot, h, units = m.groups()
        slot, units = int(slot), int(units)
        require(len(h) <= 44 and len(decode_base58(h)) == 32, "not a 32-byte hash")
        require(str(slot) == m[1] and str(units) == m[3] and 0 <= slot < 2**64
                and 0 <= units < 2**64, "invalid row integers")
        require(not rows or slot > rows[-1][0], "duplicate or unordered slot")
        rows.append((slot, h, units))
    require(len(rows) == expected_count, "wrong row count")
    return rows


def compare_rows(published, candidate, n):
    require(candidate == published[:n] and len(candidate)==n, "state/CU rows differ")
    return sum(x[2] for x in candidate)


def verify(upstream, corpus, candidate, name):
    pin = json.loads(PIN_PATH.read_text("utf-8"))
    selected = pin["profiles"][name]
    sha = subprocess.run(["git", "-C", str(upstream), "rev-parse", "HEAD"], check=True,
                         capture_output=True, text=True).stdout.strip()
    require(sha == pin["commit"], "wrong upstream commit")
    for path, expected in pin["source_blob_sha1"].items():
        require(verify_blob((upstream/path).read_bytes(), expected), "upstream blob changed: " + path)
    for path, expected in selected["artifacts"].items():
        require(sha256_file(corpus/path) == expected, "corpus artifact mismatch: " + path)
    pub = hash_rows((upstream/"research/nasdaq-day/results/hashes.txt").read_bytes(), pin["profiles"]["day"]["blocks"])
    result = hash_rows(candidate.read_bytes(), selected["blocks"])
    cu = compare_rows(pub, result, selected["blocks"])
    require(cu == selected["expected_total_cu"], "unexpected total CU")
    # A matching manifest could be copied. It is input qualification plus
    # comparison of supplied output, not physical replay or signature evidence.
    return {"schema": "crust/fang-corpus-check/v1", "profile": name, "upstream_commit": sha,
            "verified_upstream_blobs": len(pin["source_blob_sha1"]),
            "verified_corpus_artifacts": len(selected["artifacts"]),
            "expected_transactions": selected["transactions"], "state_cu_rows_match": len(result),
            "expected_books_accounts": selected["accounts"], "matched_row_cu_sum": cu,
            "candidate_rows_sha256": sha256_file(candidate), "physical_replay_verified": False,
            "signatures_verified": False, "accounts_replayed": False, "speed_comparison_valid": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream", required=True, type=Path)
    p.add_argument("--corpus", required=True, type=Path)
    p.add_argument("--candidate-rows", required=True, type=Path)
    p.add_argument("--profile", required=True, choices=("small", "day"))
    a = p.parse_args()
    print(json.dumps(verify(a.upstream, a.corpus, a.candidate_rows, a.profile), indent=2))


if __name__ == "__main__":
    main()
