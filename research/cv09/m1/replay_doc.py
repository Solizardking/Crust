"""Replay a fixed, anonymized documentation projection; not a general decoder."""
from pathlib import Path
import hashlib
import json
import tempfile
from research.cv09.replay import advance, digest

FIXTURE = Path(__file__).with_name('doc_fixture.json')

def report():
    raw = FIXTURE.read_bytes()
    doc = json.loads(raw)
    initial = doc['initial']
    expected = doc['expected']
    block = dict(doc['rpc_example_projection'], slot=1)
    # The independently published example provides the balance observations.
    # In this single example the difference in total balances equals the fee.
    fee = block['transactions'][0]['meta']['fee']
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'doc.db'
        height, state = advance(path, initial, [block])
        height_again, reopened = advance(path, initial, [block])
    if not (height == height_again == 1 and state == reopened == expected and sum(initial.values()) - sum(state.values()) == fee):
        raise AssertionError('documentation projection mismatch')
    return {'schema':'crust/cv09-doc-projection/v0', 'fixture_sha256':hashlib.sha256(raw).hexdigest(), 'state_sha256':digest(state), 'transactions':1, 'accounts':3, 'reopen_matches':True, 'observed_fee':fee, 'source':doc['source'], 'scope':'Anonymized documentation-example projection only; not raw RPC, full state, execution, consensus or protocol verification.'}

if __name__ == '__main__':
    print(json.dumps(report(), sort_keys=True, indent=2))
