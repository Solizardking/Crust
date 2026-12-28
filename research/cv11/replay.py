"""CV-11 M0: compiled fictional inventory, isolated local VM, and persistent replay."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

from crust_sdk.programs import prove
from crust_sdk.vm import LocalVm
from solders import __version__ as solders_version
from research.cv10.replay import corpus, reference, sha

HERE = Path(__file__).resolve().parent


def snapshot(vm, keys):
    return {n: vm.data(k) for n, k in sorted(keys.items())}


def amounts(vm, keys):
    return {n: vm.read('Bin', k)['amount'] for n, k in sorted(keys.items())}


def make_vm(build, saved=None):
    vm = LocalVm(build)
    initial, _ = corpus()
    keys = {n: vm.address('cv11 fixture ' + n) for n in initial}
    for n, k in keys.items():
        vm._put(k, vm.app.reserve('Bin'), saved[n] if saved is not None else bytes(vm.app.space('Bin')), vm.app.program_id)
        if saved is None:
            result = vm.send(vm.app.instruction('initialize', {'bin': k}, {'amount': initial[n]}))
            if not result.ok:
                raise RuntimeError(result)
    return vm, keys


def relocate(vm, keys, a, b, n):
    return vm.app.instruction('relocate', {'src': keys[a], 'dst': keys[b]}, {'count': n})


def seed(c, build, vm, keys):
    c.executescript('CREATE TABLE bins(name TEXT PRIMARY KEY, data BLOB NOT NULL); CREATE TABLE checkpoints(height INTEGER PRIMARY KEY, state_hash TEXT NOT NULL); CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);')
    with c:
        c.executemany('INSERT INTO bins VALUES (?,?)', snapshot(vm, keys).items())
        c.execute('INSERT INTO metadata VALUES (?,?)', ('elf', build.sha256))


def read_state(c):
    return dict(c.execute('SELECT name,data FROM bins ORDER BY name'))


def replay_range(c, vm, keys, blocks, commitments, units):
    start = c.execute('SELECT COALESCE(MAX(height),0) FROM checkpoints').fetchone()[0]
    for height, rows in blocks:
        if height != start + 1:
            raise AssertionError('block order')
        with c:
            for index, (seq, a, b, n) in enumerate(rows):
                if index != seq:
                    raise AssertionError('record order')
                result = vm.send(relocate(vm, keys, a, b, n))
                if not result.ok:
                    raise AssertionError(result)
                units.append(result.units)
            state_hash = sha(amounts(vm, keys))
            if state_hash != commitments[height]:
                raise AssertionError('reference mismatch')
            c.executemany('UPDATE bins SET data=? WHERE name=?', [(data,n) for n,data in snapshot(vm,keys).items()])
            c.execute('INSERT INTO checkpoints VALUES (?,?)', (height,state_hash))
        start = height
    return list(c.execute('SELECT height,state_hash FROM checkpoints ORDER BY height'))


def report():
    build = prove(HERE / 'bin.crust')
    initial, blocks = corpus()
    expected, ordered = reference(initial, blocks)
    commitments = dict(ordered)
    units = []
    # Uninterrupted execution and separate stop/reopen execution.
    with tempfile.TemporaryDirectory() as tmp:
        with sqlite3.connect(Path(tmp) / 'full.db') as c:
            vm, keys = make_vm(build)
            seed(c, build, vm, keys)
            assert replay_range(c, vm, keys, blocks, commitments, units) == ordered
            assert amounts(vm, keys) == expected
            full = read_state(c)
        c.close()
        with sqlite3.connect(Path(tmp) / 'resume.db') as c:
            vm, keys = make_vm(build)
            seed(c, build, vm, keys)
            assert replay_range(c, vm, keys, blocks[:50], commitments, units) == ordered[:50]
            before = snapshot(vm, keys)
            # Ordinary inventory request with insufficient stock; same owned local fixture.
            result = vm.send(relocate(vm, keys, 'bin-0', 'bin-1', 1), relocate(vm, keys, 'bin-2', 'bin-3', 1000000))
            assert not result.ok and snapshot(vm, keys) == before
            assert read_state(c) == before
            assert c.execute('SELECT MAX(height) FROM checkpoints').fetchone()[0] == 50
        c.close()
        with sqlite3.connect(Path(tmp) / 'resume.db') as c:
            assert c.execute('SELECT value FROM metadata WHERE key=?',('elf',)).fetchone()[0] == build.sha256
            saved = read_state(c)
            vm, keys = make_vm(build, saved)
            assert snapshot(vm, keys) == before
            assert sha(amounts(vm, keys)) == commitments[50]
            assert replay_range(c, vm, keys, blocks[50:], commitments, units) == ordered
            assert amounts(vm, keys) == expected and read_state(c) == full
        c.close()
    return {
        'schema':'crust/cv11-native-program-replay/v0',
        'source_sha256':hashlib.sha256((HERE/'bin.crust').read_bytes()).hexdigest(),
        'elf_sha256':build.sha256,'elf_bytes':len(build.elf),
        'scoped_rules':len(build.receipt['rules']), 'proof_status':build.receipt['status'],
        'byte_correspondence':build.receipt['bytes']['status'], 'solders':solders_version,
        'blocks':len(blocks),'accounts':len(initial),'records_per_run':sum(len(rows) for _,rows in blocks),
        'successful_relocations_executed':len(units),'block_commitments_matched':2*len(ordered),
        'checkpoint':50,'ordinary_local_vm_transaction_rollback_matches':True,
        'persisted_final_data_match':True,'state_sha256':sha(expected),
        'min_cu':min(units),'max_cu':max(units),
        'scope':'Fictional inventory on local LiteSVM, generated sBPF and scoped written rules; no Lean, Agave reference run, signature verification, bank hash, real funds, network, forced crash or validator deployment.'}


if __name__ == '__main__':
    print(json.dumps(report(),indent=2,sort_keys=True))
