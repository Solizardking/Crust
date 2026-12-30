"""Native host stock-bin replay and forced checkpoint recovery (fictional only)."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile

from compiler.codegen_rust import generate_rust
from research.cv10.replay import corpus, reference, sha

HERE = Path(__file__).resolve().parent


def digest(data): return hashlib.sha256(data).hexdigest()


def build(folder):
    generated = generate_rust((HERE/'stock.crust').read_text())
    source = generated + '\n' + (HERE/'runner.rs').read_text()
    src = folder/'native.rs'; src.write_text(source)
    exe = folder/'native'
    rustc = os.environ.get('RUSTC','rustc')
    version = subprocess.check_output([rustc,'--version'],text=True).strip()
    subprocess.run([rustc,'--edition=2021','-C','opt-level=3','-A','dead_code','-o',str(exe),str(src)],check=True)
    return exe, digest(source.encode()), version


def pack(value): return struct.pack('<Q', value)
def unpack(value): return struct.unpack('<Q',value)[0]


def state(c): return {n:unpack(v) for n,v in c.execute('SELECT name,data FROM bins ORDER BY name')}


def worker(path, exe, crash=False):
    initial, blocks = corpus(); expected, commitments = reference(initial,blocks)
    c = sqlite3.connect(path)
    c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA synchronous=FULL')
    c.executescript('CREATE TABLE IF NOT EXISTS bins (name TEXT PRIMARY KEY,data BLOB NOT NULL); CREATE TABLE IF NOT EXISTS blocks (height INTEGER PRIMARY KEY, commitment TEXT NOT NULL); CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY,value TEXT NOT NULL);')
    fixture = sha([initial,blocks]); pin = digest(exe.read_bytes())
    if not c.execute('SELECT count(*) FROM metadata').fetchone()[0]:
        with c:
            c.executemany('INSERT INTO bins VALUES (?,?)',[(k,pack(v)) for k,v in initial.items()]); c.executemany('INSERT INTO metadata VALUES (?,?)',[('fixture',fixture),('native',pin)])
    else:
        assert dict(c.execute('SELECT key,value FROM metadata'))=={'fixture':fixture,'native':pin}
    seen=list(c.execute('SELECT height,commitment FROM blocks ORDER BY height'))
    start=len(seen)
    assert seen == commitments[:start]
    assert sha(state(c)) == (commitments[start-1][1] if start else sha(initial))
    # A persistent native subprocess executes every checked arithmetic transition.
    with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as native:
        for height, rows in blocks[start:]:
            with c:
                for index,(seq,a,b,count) in enumerate(rows):
                    assert seq==index
                    old=state(c)
                    native.stdin.write(f'{old[a]} {old[b]} {count}\n'); native.stdin.flush()
                    values=native.stdout.readline().split()
                    if len(values)!=2: raise RuntimeError(f'ordinary fixture refused: {values}')
                    x,y=map(int,values)
                    c.executemany('UPDATE bins SET data=? WHERE name=?',[(pack(x),a),(pack(y),b)])
                    if crash and height==51 and index==9:
                        os._exit(73)  # no database commit; process exits mid-block
                actual=sha(state(c)); assert actual==commitments[height-1][1]
                c.execute('INSERT INTO blocks VALUES (?,?)',(height,actual))
        native.stdin.close(); assert native.wait()==0
    assert state(c)==expected
    assert list(c.execute('SELECT height,commitment FROM blocks ORDER BY height'))==commitments
    c.close()
    return {'resumed_at':start,'blocks':len(blocks),'state_sha256':sha(expected)}


def run(out):
    exe, generated_hash, version = build(out)
    original=out/'full.db'; restarted=out/'recovered.db'
    assert not original.exists() and not restarted.exists()
    def launch(path, crash=False):
        cmd=[sys.executable,'-B','-m','research.cv12.replay','--worker',str(path),str(exe)]
        if crash: cmd += ['crash']
        p=subprocess.run(cmd,capture_output=True,text=True)
        if p.returncode!=(73 if crash else 0): raise RuntimeError(p.stderr or f'exit {p.returncode}')
        return None if crash else json.loads(p.stdout)
    first=launch(original); launch(restarted,True); second=launch(restarted)
    assert first.pop('resumed_at')==0 and second.pop('resumed_at')==50 and first==second
    with sqlite3.connect(original) as full, sqlite3.connect(restarted) as restored:
        assert list(full.execute('SELECT * FROM bins ORDER BY name'))==list(restored.execute('SELECT * FROM bins ORDER BY name'))
        assert list(full.execute('SELECT * FROM blocks ORDER BY height'))==list(restored.execute('SELECT * FROM blocks ORDER BY height'))
    full.close(); restored.close()
    cv11 = json.loads((HERE.parent/'cv11'/'receipt.json').read_text())
    lean = json.loads((HERE.parent/'cv11'/'m1'/'receipt.json').read_text())
    assert first['state_sha256'] == cv11['state_sha256'] == lean['state_sha256']
    result={'schema':'crust/cv12-native-host/v0','generated_source_sha256':generated_hash,
      'crust_source_sha256':digest((HERE/'stock.crust').read_bytes()),'runner_sha256':digest((HERE/'runner.rs').read_bytes()),
      'blocks':100,'records_per_run':2000,'accounts':12,'interrupted_after_record':1010,'recovered_checkpoint':50,
      'matching_completed_block_commitments':200,'persisted_bin_bytes_equal':True,'state_sha256':first['state_sha256'],
      'cv11_lean_and_litesvm_final_state_matches':True,
      'scope':'Generated checked Rust host arithmetic for fictional inventory; independent native process with SQLite wrapper and forced wrapper exit. Not the same ELF, Solana consensus, full state storage, or validator deployment.'}
    # Platform-specific executable hashes live separately from the portable receipt.
    (out/'native-artifact.json').write_text(json.dumps({'rustc':version,'sha256':digest(exe.read_bytes()),'bytes':exe.stat().st_size},indent=2)+'\n')
    return result


if __name__ == '__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        print(json.dumps(worker(Path(sys.argv[2]),Path(sys.argv[3]),len(sys.argv)>4)))
    elif len(sys.argv)==2:
        out=Path(sys.argv[1]).resolve(); out.mkdir(parents=True,exist_ok=False)
        print(json.dumps(run(out),indent=2,sort_keys=True))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(run(Path(tmp)),indent=2,sort_keys=True))
