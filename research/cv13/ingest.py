"""Offline observation of owned, empty local Agave block envelopes only."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

HERE = Path(__file__).resolve().parent
PIN = 'c656e6cb826426d027ebe016a791eca1a24b0007e93a76e3244883f1fe4a8546'
ALPHABET = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def digest(raw): return hashlib.sha256(raw).hexdigest()


def hash32(value):
    if not isinstance(value,str) or not 32 <= len(value) <= 44:
        raise ValueError('expected block hash string')
    n=0
    for ch in value:
        if ch not in ALPHABET: raise ValueError('expected base58 block hash')
        n=n*58+ALPHABET.index(ch)
    size=(n.bit_length()+7)//8
    if len(value)-len(value.lstrip('1'))+size != 32:
        raise ValueError('expected 32-byte block hash')
    return value


def project(raw, slot):
    if type(slot) is not int or not 0 <= slot <= 2**63-1: raise ValueError('slot')
    envelope=json.loads(raw)
    if envelope.get('jsonrpc')!='2.0' or 'error' in envelope:
        raise ValueError('not a successful RPC envelope')
    block=envelope.get('result')
    if not isinstance(block,dict): raise ValueError('block not available')
    if block.get('transactions') != []: raise ValueError('M0 only accepts empty block envelopes')
    parent=block['parentSlot']; height=block['blockHeight']; timestamp=block['blockTime']
    if type(parent) is not int or not 0 <= parent < slot: raise ValueError('parent slot')
    if type(height) is not int or not 0 <= height <= 2**63-1: raise ValueError('block height')
    if timestamp is not None and (type(timestamp) is not int or not -2**63 <= timestamp <= 2**63-1): raise ValueError('block time')
    return (slot,parent,height,timestamp,hash32(block['blockhash']),hash32(block['previousBlockhash']),digest(raw))


def ingest(db, entries):
    """Persist observed ordered empty envelopes, not a validator ledger or bank."""
    with sqlite3.connect(db) as c:
        c.execute('CREATE TABLE IF NOT EXISTS observed (slot INTEGER PRIMARY KEY,parent INTEGER,height INTEGER,ts INTEGER,blockhash TEXT,previous TEXT,capture_sha256 TEXT)')
        rows=list(c.execute('SELECT * FROM observed ORDER BY slot'))
        for raw,slot in entries:
            row=project(raw,slot)
            existing=next((x for x in rows if x[0]==slot),None)
            if existing is not None:
                if existing!=row: raise ValueError('different stored envelope')
                continue
            if rows and (row[0]<=rows[-1][0] or row[1]!=rows[-1][0] or row[5]!=rows[-1][4] or row[2]!=rows[-1][2]+1):
                raise ValueError('non-contiguous observed envelope')
            with c: c.execute('INSERT INTO observed VALUES (?,?,?,?,?,?,?)',row)
            rows.append(row)
    c.close()
    return rows


def report(raw, slot):
    row=project(raw,slot)
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'observed.db'
        first=ingest(db,[(raw,slot)])
        restored=ingest(db,[(raw,slot)])
        assert first==restored==[row]
    return {'schema':'crust/cv13-local-empty-envelope/v0','slot':row[0],'parent_slot':row[1],'block_height':row[2],
            'block_time':row[3],'blockhash':row[4],'previous_blockhash':row[5],'capture_sha256':row[6],
            'empty_envelopes_observed':1,'transactions_executed':0,'clean_reopen_matches':True,
            'scope':'Owner-exported local Agave empty RPC envelope; observed fields only. Not authenticated consensus, block execution, account reconstruction, bank hash or validator.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--block',type=Path,default=HERE/'block.json');p.add_argument('--slot',type=int,default=32)
    a=p.parse_args()
    raw=a.block.read_bytes()
    if a.block==HERE/'block.json' and digest(raw)!=PIN: raise ValueError('fixture drift')
    print(json.dumps(report(raw,a.slot),indent=2,sort_keys=True))

if __name__=='__main__': main()
