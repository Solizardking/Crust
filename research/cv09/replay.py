"""Offline, synthetic getBlock-shaped balance observation. No RPC or execution."""
import hashlib
import json
from pathlib import Path
import sqlite3
import sys


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def fixture():
    # Fictional identifiers; only the legacy JSON balance metadata shape is modeled.
    state = {f'fixture-{i}': 10000 for i in range(8)}
    initial = dict(state)
    blocks = []
    for slot in range(1, 101):
        txs = []
        for i in range(10):
            a, b = f'fixture-{(slot+i)%8}', f'fixture-{(slot+i+1)%8}'
            pre = [state[a], state[b]]
            amt = (slot+i)%23+1
            state[a] -= amt
            state[b] += amt
            txs.append({'version':'legacy','transaction':{'message':{'accountKeys':[a,b]}}, 'meta':{'err':None,'preBalances':pre,'postBalances':[state[a],state[b]]}})
        blocks.append({'slot':slot,'parentSlot':slot-1,'transactions':txs})
    return initial, blocks, state


def replay(db, initial, blocks):
    with sqlite3.connect(db) as conn:
        conn.executescript('CREATE TABLE IF NOT EXISTS balances (account TEXT PRIMARY KEY, amount TEXT NOT NULL); CREATE TABLE IF NOT EXISTS checkpoint (id INTEGER PRIMARY KEY, slot INTEGER, fixture_hash TEXT);')
        identity = digest([initial, blocks])
        saved = conn.execute('SELECT slot, fixture_hash FROM checkpoint WHERE id=1').fetchone()
        if saved is None:
            with conn:
                conn.executemany('INSERT INTO balances VALUES (?,?)', [(k,str(v)) for k,v in initial.items()])
                conn.execute('INSERT INTO checkpoint VALUES (1,0,?)',(identity,))
            start = 0
        else:
            start, previous_identity = saved
            if previous_identity != identity:
                raise ValueError('fixture identity changed')
        return start


def advance(db, initial, blocks, stop=None):
    start = replay(db, initial, blocks)
    with sqlite3.connect(db) as conn:
        for block in blocks[start:stop]:
            slot = block['slot']
            if slot != start+1 or block['parentSlot'] != start:
                raise ValueError('unsupported fixture ordering')
            with conn:
                for tx in block['transactions']:
                    if tx['version'] != 'legacy' or tx['meta']['err'] is not None:
                        raise ValueError('only ordinary successful legacy fixtures supported')
                    keys = tx['transaction']['message']['accountKeys']
                    pre, post = tx['meta']['preBalances'], tx['meta']['postBalances']
                    if len(keys) != len(pre) or len(keys) != len(post) or len(set(keys)) != len(keys):
                        raise ValueError('unsupported balance fixture shape')
                    for key, before, after in zip(keys, pre, post):
                        if type(before) is not int or type(after) is not int or not 0 <= before <= 2**64-1 or not 0 <= after <= 2**64-1:
                            raise ValueError('unsupported balance value')
                        current = conn.execute('SELECT amount FROM balances WHERE account=?',(key,)).fetchone()
                        if current is None or int(current[0]) != before:
                            raise ValueError('fixture continuity mismatch')
                        conn.execute('UPDATE balances SET amount=? WHERE account=?',(str(after),key))
                conn.execute('UPDATE checkpoint SET slot=? WHERE id=1',(slot,))
            start = slot
        return start, dict((k,int(v)) for k,v in conn.execute('SELECT account,amount FROM balances'))


def main():
    # User selects a new local database, never a live validator ledger.
    import tempfile
    initial, blocks, expected = fixture()
    with tempfile.TemporaryDirectory() as d:
        first = Path(d)/'full.db'; second = Path(d)/'resume.db'
        full_height, full = advance(first, initial, blocks)
        checkpoint, _ = advance(second, initial, blocks, stop=50)
        height, resumed = advance(second, initial, blocks)
        assert full_height == height == 100 and full == resumed == expected
        print(json.dumps({'schema':'crust/cv09-balance-observation/v0','mode':'fictional-offline-balance-metadata','blocks':height,'transactions':sum(len(b['transactions']) for b in blocks),'accounts':len(expected),'checkpoint':checkpoint,'fixture_sha256':digest([initial, blocks]),'final_sha256':digest(expected),'matched':True,'scope':'Metadata reconstruction only; no transaction execution, real block decoding, consensus or networking.'}, sort_keys=True, indent=2))


if __name__ == '__main__': main()
