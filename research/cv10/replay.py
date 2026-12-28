"""Offline fictional record executor; no network, signatures or live ledger."""
from pathlib import Path
import hashlib,json,sqlite3,tempfile


def sha(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def corpus():
    initial={f'bin-{n}':1000 for n in range(12)}
    # Ordinary fictional stock relocations, not financial transactions.
    blocks=[]
    for block in range(1,101):
        rows=[]
        for index in range(20):
            a=(block+index)%12
            b=(a+1)%12
            rows.append((index,f'bin-{a}',f'bin-{b}',1+(index%3)))
        blocks.append((block,rows))
    return initial,blocks


def reference(initial,blocks):
    state=dict(initial); commitments=[]
    for height,rows in blocks:
        for _,a,b,n in rows:
            state[a]-=n; state[b]+=n
        commitments.append((height,sha(state)))
    return state,commitments


def open_db(path,initial,blocks):
    c=sqlite3.connect(path)
    c.executescript('CREATE TABLE IF NOT EXISTS bins (name TEXT PRIMARY KEY, amount INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS checkpoints (height INTEGER PRIMARY KEY, state_hash TEXT NOT NULL); CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);')
    fixture=sha([initial,blocks]); saved=c.execute('SELECT value FROM metadata WHERE key=?',('fixture',)).fetchone()
    if not saved:
        with c:
            c.executemany('INSERT INTO bins VALUES (?,?)', initial.items())
            c.execute('INSERT INTO metadata VALUES (?,?)',('fixture',fixture))
    elif saved[0]!=fixture: raise ValueError('different fixture')
    return c


def state(c):
    return dict(c.execute('SELECT name,amount FROM bins ORDER BY name'))


def advance(c,blocks,until=None):
    start=c.execute('SELECT COALESCE(MAX(height),0) FROM checkpoints').fetchone()[0]
    for height,rows in blocks[start:until]:
        assert height==start+1
        with c:
            for index,(seq,a,b,n) in enumerate(rows):
                assert seq==index
                c.execute('UPDATE bins SET amount=amount-? WHERE name=?',(n,a))
                c.execute('UPDATE bins SET amount=amount+? WHERE name=?',(n,b))
            c.execute('INSERT INTO checkpoints VALUES (?,?)',(height,sha(state(c))))
        start=height
    return list(c.execute('SELECT height,state_hash FROM checkpoints ORDER BY height'))


def report():
    initial,blocks=corpus(); expected,commits=reference(initial,blocks)
    with tempfile.TemporaryDirectory() as d:
        first=Path(d)/'full.db'; second=Path(d)/'restart.db'
        with open_db(first,initial,blocks) as c:
            got=advance(c,blocks); assert got==commits and state(c)==expected
        c.close()
        with open_db(second,initial,blocks) as c:
            partial=advance(c,blocks,until=50); assert len(partial)==50
            before=state(c)
            # Explicit ordinary local database rollback rehearsal. Not a Solana error case.
            c.execute('BEGIN'); c.execute('UPDATE bins SET amount=amount+1 WHERE name=?',('bin-0',)); c.execute('UPDATE bins SET amount=amount-1 WHERE name=?',('bin-1',)); c.rollback()
            assert state(c)==before and c.execute('SELECT MAX(height) FROM checkpoints').fetchone()[0]==50
        c.close()
        with open_db(second,initial,blocks) as c:
            resumed=advance(c,blocks); assert resumed==commits and state(c)==expected
        c.close()
    return {'schema':'crust/cv10-fictional-state/v0','blocks':len(blocks),'ordinary_records':sum(len(x[1]) for x in blocks),'accounts':len(initial),'block_commitments_matched':len(commits),'checkpoint':50,'local_database_rollback_matches':True,'final_sha256':sha(expected),'fixture_sha256':sha([initial,blocks]),'scope':'Fictional SQLite bookkeeping, ordinary clean reopen and explicit database rollback only; not Solana transaction rollback, execution, Lean proof, crash recovery, or network client.'}

if __name__=='__main__': print(json.dumps(report(),sort_keys=True,indent=2))
