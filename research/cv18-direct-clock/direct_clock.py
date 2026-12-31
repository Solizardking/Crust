"""Test-lab input acquisition for CV17; no hash search, no network or voting."""
import argparse
import hashlib
import json
from pathlib import Path
import re

PIN = "cc3309b573fc46ea7e5beece3bcfb2b455cf3599"
BANK_BLOB = "5c30cc980bb0713842214a5eb3cf29e98339092c"
MARK = "CRUST_DIRECT_FOOTER_CLOCK"
# Match only the exact dedicated marker from the pinned instrumentation site.
RECORD = re.compile(r"\b" + MARK + r" slot=(\d+) nanos=(-?\d+)\s*$")
ANCHOR = "        self.store_account_and_update_capitalization(&NANOSECOND_CLOCK_ACCOUNT, &alpenclock_acct);"
INSERT = ANCHOR + '\n        info!("CRUST_DIRECT_FOOTER_CLOCK slot={} nanos={}", self.slot, unix_timestamp_nanos);'

def instrument(source):
    """Return an instrumented copy of the specific source, never patch in place."""
    if source.count(ANCHOR) != 1 or MARK in source:
        raise ValueError("unexpected or already instrumented source")
    return source.replace(ANCHOR, INSERT)

def extract(log, first, last):
    if type(first) is not int or type(last) is not int or not 0 <= first <= last or last-first > 100000:
        raise ValueError("invalid bounded range")
    seen = {}
    for line in log.splitlines():
        if MARK not in line:
            continue
        m = RECORD.search(line)
        if not m:
            raise ValueError("malformed direct timestamp marker")
        slot, timestamp = map(int, m.groups())
        if not 0 < timestamp < 1 << 63:
            raise ValueError("out-of-range clock")
        if slot in seen and seen[slot] != timestamp:
            raise ValueError("conflicting clock for same slot")
        seen[slot] = timestamp
    times = {str(slot): seen[slot] for slot in range(first,last+1) if slot in seen}
    if len(times) != last-first+1:
        raise ValueError("missing direct clock; no hash-derived fallback")
    if any(a >= b for a,b in zip(times.values(),list(times.values())[1:])):
        raise ValueError("non-increasing direct clock")
    return times

def replay(folder):
    from research.cv_state_01 import pilot
    from research.cv17 import whole_bank
    evidence = pilot.Evidence(folder)
    before, after = evidence.snapshot("before"), evidence.snapshot("after")
    raw = evidence.raw("validator.log")
    times = extract(raw.decode(),before.slot+1,after.slot)
    # Only call the historical comparison with explicitly supplied input values.
    # It retains its historical receipt label; don't rewrite it as independent.
    result = whole_bank.receipt(times,evidence)
    return {"schema":"crust/cv18-direct-clock-replay/v1",
            "source_log_sha256": hashlib.sha256(raw).hexdigest(),
            "clock_input":"direct instrumented reference runtime marker; no hash search",
            "clock_input_values":times,
            "historical_comparator_result": {k:result[k] for k in ("blocks","bank_hashes_same","different","accounts_at_the_end_same")},
            "provenance_authenticated":False,
            "consensus_verified":False,
            "voting_ready":False}

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    sp=p.add_subparsers(dest="action",required=True)
    q=sp.add_parser("instrument");q.add_argument("source",type=Path);q.add_argument("out",type=Path)
    q=sp.add_parser("replay");q.add_argument("evidence",type=Path)
    a=p.parse_args()
    if a.action=="instrument":
        raw = a.source.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != BANK_BLOB:
            raise SystemExit("bank.rs does not match pinned upstream blob")
        with a.out.open("x") as f:
            f.write(instrument(raw.decode()))
    else:
        print(json.dumps(replay(a.evidence),indent=2,sort_keys=True))
