"""Persist and compare one captured ordinary local balance observation with native Crust arithmetic."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
from compiler.codegen_rust import generate_rust
from research.cv13.m2.replay import report as previous, HERE as M2

HERE=Path(__file__).resolve().parent


def digest(data): return hashlib.sha256(data).hexdigest()


def run(folder):
    prior=previous(); assert prior==json.loads((M2/'receipt.json').read_text())
    row=json.loads((M2/'projection.json').read_text())
    generated=generate_rust((M2/'balance.crust').read_text())+'\n'+(HERE/'runner.rs').read_text()
    src=folder/'native.rs'; src.write_text(generated); exe=folder/'native'
    rustc=os.environ.get('RUSTC','rustc'); version=subprocess.check_output([rustc,'--version'],text=True).strip()
    subprocess.run([rustc,'--edition=2021','-A','dead_code','-C','opt-level=3','-o',str(exe),str(src)],check=True)
    args=[*row['pre_balances'],prior['amount_lamports'],prior['fee_lamports']]
    got=list(map(int,subprocess.check_output([str(exe),*map(str,args)],text=True).split()))
    assert got==row['post_balances']
    db=folder/'observed.db'; assert not db.exists()
    pack=lambda v:struct.pack('<Q',v)
    expected=[(row['slot'],i,pack(a),pack(b),pack(c)) for i,(a,b,c) in enumerate(zip(row['pre_balances'],row['post_balances'],got,strict=True))]
    with sqlite3.connect(db) as c:
        c.execute('CREATE TABLE observations(slot INTEGER, position INTEGER, before BLOB, observed BLOB, calculated BLOB, PRIMARY KEY(slot,position))')
        c.execute('CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        with c:
            c.executemany('INSERT INTO observations VALUES (?,?,?,?,?)',expected)
            c.executemany('INSERT INTO metadata VALUES (?,?)',[('projection_sha256',prior['projection_sha256']),('native_sha256',digest(exe.read_bytes()))])
    c.close()
    with sqlite3.connect(db) as c:
        restored=list(c.execute('SELECT * FROM observations ORDER BY slot,position'))
        assert restored==expected
        assert dict(c.execute('SELECT * FROM metadata'))=={'projection_sha256':prior['projection_sha256'],'native_sha256':digest(exe.read_bytes())}
    c.close()
    (folder/'artifact.json').write_text(json.dumps({'rustc':version,'sha256':digest(exe.read_bytes()),'bytes':exe.stat().st_size},indent=2)+'\n')
    return {'schema':'crust/cv13-m3-native-observation/v0','slot':row['slot'],'ordinary_captured_transactions':1,'native_balance_fields_matched':len(got),
            'same_interpreter_generated_python_and_native_values':True,'persisted_observation_reopen_matches':True,'projection_sha256':prior['projection_sha256'],
            'generated_source_sha256':digest(generated.encode()), 'balance_state_sha256':digest(b''.join(map(pack,got))),
            'scope':'Fixed local test faucet arithmetic projection and indexed observation storage; no account ownership reconstruction, transaction execution, signatures, bank or network consensus.'}

if __name__=='__main__':
    import sys
    if len(sys.argv)==2:
        folder=Path(sys.argv[1]).resolve(); folder.mkdir(parents=True,exist_ok=False); print(json.dumps(run(folder),indent=2,sort_keys=True))
    else:
        with tempfile.TemporaryDirectory() as tmp: print(json.dumps(run(Path(tmp)),indent=2,sort_keys=True))
