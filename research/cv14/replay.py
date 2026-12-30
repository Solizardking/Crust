"""Two captured local test observations with stable account aliases; not a bank."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
from compiler.codegen_rust import generate_rust
from research.cv13.m2.replay import HERE as M2, report as previous
from research.cv13.m3.replay import HERE as M3

HERE=Path(__file__).resolve().parent

def sha(x): return hashlib.sha256(x).hexdigest()
def pack(x): return struct.pack('<Q',x)
def unpack(x): return struct.unpack('<Q',x)[0]


def state(c): return {k:unpack(v) for k,v in c.execute('SELECT alias,amount FROM account_observations ORDER BY alias')}

def advance(path, rows, exe, fixture):
    c=sqlite3.connect(path)
    c.executescript('CREATE TABLE IF NOT EXISTS account_observations(alias TEXT PRIMARY KEY,amount BLOB NOT NULL); CREATE TABLE IF NOT EXISTS checkpoints(slot INTEGER PRIMARY KEY,state_hash TEXT NOT NULL); CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
    pin=sha(exe.read_bytes())
    info=dict(c.execute('SELECT * FROM metadata'))
    if not info:
        with c:
            c.executemany('INSERT INTO account_observations VALUES (?,?)',[(k,pack(v)) for k,v in zip(rows[0]['account_ids'],rows[0]['pre'],strict=True)])
            c.executemany('INSERT INTO metadata VALUES (?,?)',[('fixture',fixture),('native',pin)])
    else: assert info=={'fixture':fixture,'native':pin}
    stored=list(c.execute('SELECT * FROM checkpoints ORDER BY slot'))
    # Reopen only this fixed, ordered selected-observation corpus, not a continuous chain.
    assert [x[0] for x in stored]==[r['slot'] for r in rows[:len(stored)]]
    if stored:
        assert stored[-1][1]==sha(b''.join(pack(v) for _,v in sorted(state(c).items())))
    for r in rows[len(stored):]:
        keys=r['account_ids']; old=state(c)
        assert [old[k] for k in keys]==r['pre']
        args=[*r['pre'],r['amount'],r['fee']]
        out=list(map(int,subprocess.check_output([str(exe),*map(str,args)],text=True).split()))
        assert out==r['post'] and sum(r['pre'])-sum(out)==r['fee']
        with c:
            c.executemany('UPDATE account_observations SET amount=? WHERE alias=?',[(pack(v),k) for k,v in zip(keys,out,strict=True)])
            c.execute('INSERT INTO checkpoints VALUES (?,?)',(r['slot'],sha(b''.join(pack(v) for _,v in sorted(state(c).items())))))
    result=(state(c),list(c.execute('SELECT * FROM checkpoints ORDER BY slot')))
    c.close(); return result


def report():
    raw=(HERE/'projection.json').read_bytes(); fixture=sha(raw); rows=json.loads(raw)['rows']
    assert len(rows)==2 and rows[0]['slot']==754 and rows[1]['slot']==1857
    assert rows[0]['captures_sha256']==previous()['captures_sha256']
    assert rows[0]['account_ids']==rows[1]['account_ids'] and rows[0]['post']==rows[1]['pre']
    generated=generate_rust((M2/'balance.crust').read_text())+'\n'+(M3/'runner.rs').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp); src=path/'native.rs'; src.write_text(generated); exe=path/'native'
        rustc=os.environ.get('RUSTC','rustc')
        subprocess.run([rustc,'--edition=2021','-A','dead_code','-C','opt-level=3','-o',str(exe),str(src)],check=True)
        whole=advance(path/'whole.db',rows,exe,fixture)
        first=advance(path/'resumed.db',rows[:1],exe,fixture)
        resumed=advance(path/'resumed.db',rows,exe,fixture)
        assert first[1]==whole[1][:1] and whole==resumed
        assert [whole[0][k] for k in rows[-1]['account_ids']]==rows[-1]['post']
    return {'schema':'crust/cv14-m0-local-account-continuity/v0','observed_slots':[r['slot'] for r in rows], 'observed_transactions':len(rows),
            'stable_account_aliases':len(rows[0]['account_ids']),'native_balance_fields_matched_per_run':6,'matching_checkpoints_per_run':2,
            'restart_after_slot':754,'account_continuity_matches':True,'clean_reopen_matches':True,'fixture_sha256':fixture,
            'generated_source_sha256':sha(generated.encode()),'last_state_sha256':whole[1][-1][1],
            'scope':'Two selected, non-contiguous local faucet observations by stable address aliases, native arithmetic and persisted observed values only; gaps are unobserved, no bank execution, signatures, full account data or consensus.'}

if __name__=='__main__': print(json.dumps(report(),indent=2,sort_keys=True))
