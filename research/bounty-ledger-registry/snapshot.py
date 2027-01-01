"""Build a deterministic, public-only snapshot locally. Never signs or sends transactions."""
import argparse
import hashlib
import json
import re
import struct
from decimal import Decimal
from pathlib import Path

STATES = {'open': 1, 'active': 2, 'accepted': 3, 'paid': 4}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def project(ledger, commit):
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('expected full immutable Git commit')
    rows = []
    seen = set()
    for slot in ledger['slots']:
        slot_id = slot['slot_id']
        if slot_id in seen:
            raise ValueError('duplicate slot')
        seen.add(slot_id)
        login = slot.get('contributor') or ''
        uid = slot.get('contributor_id') or 0
        if login and (not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?', login) or not 0 < uid < 2**64):
            raise ValueError('invalid public GitHub identity')
        if not login and uid:
            raise ValueError('missing public login')
        issue = int(slot['issue'])
        reward = Decimal(str(slot['reward_sol'])) * 10**9
        if not 0 < issue < 2**64 or reward != reward.to_integral_value() or not 0 <= reward < 2**64:
            raise ValueError('invalid issue/reward')
        rows.append({'slot_id': slot_id, 'issue_url': slot.get('issue_url') or f"https://github.com/{ledger['repo']}/issues/{issue}", 'issue': issue,
                     'github_login': login, 'github_id': uid, 'state': STATES[slot['status']],
                     'reward_lamports_equivalent': int(reward)})
    return {'schema': 'crust/bounty-public-snapshot/v1', 'repo': ledger['repo'], 'source_commit': commit,
            'rows': sorted(rows, key=lambda row: row['slot_id'])}

def pack_row(snapshot, row):
    encoded = row['github_login'].encode('ascii')
    return bytes.fromhex(digest(snapshot)) + bytes.fromhex(digest(row)) + struct.pack(
        '<QQ5QQQQ', row['github_id'], len(encoded), *struct.unpack('<5Q', encoded.ljust(40, b'\0')),
        row['issue'], row['state'], row['reward_lamports_equivalent'])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ledger', type=Path)
    parser.add_argument('commit')
    parser.add_argument('output', type=Path)
    a = parser.parse_args()
    snapshot = project(json.loads(a.ledger.read_text()), a.commit)
    result = {'snapshot_sha256': digest(snapshot), 'snapshot': snapshot,
              'row_hashes': [digest(r) for r in snapshot['rows']]}
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print('rows', len(snapshot['rows']), 'snapshot_sha256', result['snapshot_sha256'])

if __name__ == '__main__':
    main()
