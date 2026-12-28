"""Optional owner-run Agave 4.5.2 comparison, fresh isolated loopback fixture only."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import time

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction
from crust_sdk.app import App
from native.agave_replay import rpc, ready_blockhash, simulate, verify_image
from native.agave_suite import genesis
from .compare import compare, HERE


def prepare(build, samples):
    # This set is generated only from the ordinary owned local fictional corpus.
    pid = Pubkey.from_bytes(hashlib.sha256(b'cv11 local fixture program').digest())
    payer = Pubkey.new_unique()
    app = App(build.idl, str(pid))
    accounts, cases = {}, []
    for i, (count, a, b, want_a, want_b) in enumerate(samples):
        left = Pubkey.from_bytes(hashlib.sha256(f'cv11 sample {i} left'.encode()).digest())
        right = Pubkey.from_bytes(hashlib.sha256(f'cv11 sample {i} right'.encode()).digest())
        accounts[left], accounts[right] = (pid, a), (pid, b)
        wrapped = app.instruction('relocate', {'src': str(left), 'dst': str(right)}, {'count': count})
        ix = Instruction(pid, wrapped.data, [AccountMeta(left, False, True), AccountMeta(right, False, True)])
        cases.append((ix, [left,right], [want_a,want_b]))
    return pid, payer, accounts, cases


def run(validator, output):
    receipt, build, samples = compare()
    assert receipt == json.loads((HERE/'receipt.json').read_text())
    validator = str(Path(validator).expanduser().resolve(strict=True))
    version = subprocess.check_output([validator,'--version'],text=True)
    if not re.match(r'solana-test-validator 4\.5\.2\s',version):
        raise RuntimeError('Expected local Agave 4.5.2')
    output.mkdir(parents=True,exist_ok=False)
    port = 18999
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',port))
    pid, payer, accounts, cases = prepare(build,samples)
    logname = output/'validator.log'
    with tempfile.TemporaryDirectory(prefix='local-fixture-',dir=output) as tmp:
        root = Path(tmp)
        extra = genesis(root, {'stock':(pid,build.elf)},accounts)
        with logname.open('w') as log:
            child = subprocess.Popen([validator,'--ledger',str(root/'ledger'),'--bind-address','127.0.0.1',
              '--rpc-port',str(port),'--faucet-port','19901','--dynamic-port-range','20200-20300',
              '--mint',str(payer), *extra],cwd=root,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(60):
                    if child.poll() is not None: raise RuntimeError('Validator exited; inspect log')
                    try:
                        if rpc(port,'getHealth') == 'ok': break
                    except (OSError, RuntimeError): pass
                    time.sleep(1)
                else: raise RuntimeError('Local validator health timed out')
                assert rpc(port,'getVersion')['solana-core']=='4.5.2'
                slot = verify_image(port,pid,build.elf)
                units, digest = [],hashlib.sha256()
                for i,(ix,keys,want) in enumerate(cases):
                    bank,bh = ready_blockhash(port,slot)
                    for k in keys:
                        acc=rpc(port,'getAccountInfo',str(k),{'encoding':'base64'})['value']
                        assert acc['owner']==str(pid) and base64.b64decode(acc['data'][0])==accounts[k][1]
                    tx=Transaction.new_unsigned(Message.new_with_blockhash([ix],payer,Hash.from_string(bh)))
                    got=simulate(port,base64.b64encode(bytes(tx)).decode(),bank,i,None,logname,list(map(str,keys)))
                    for acc,expected in zip(got['accounts'],want,strict=True):
                        assert acc['owner']==str(pid) and acc['lamports']==10000000
                        data=base64.b64decode(acc['data'][0],validate=True)
                        assert data==expected
                        digest.update(data)
                    units.append(got['unitsConsumed'])
                return {'schema':'crust/cv11-m1-agave/v1','agave_version':'4.5.2','elf_sha256':build.sha256,
                        'matched_snapshots':len(cases),'account_data_sha256':digest.hexdigest(),
                        'min_cu':min(units),'max_cu':max(units),
                        'scope':'Ordinary isolated unsigned loopback simulation; not continuous Agave block execution, rollback, consensus or public deployment.'}
            finally:
                child.terminate()
                try: child.wait(timeout=8)
                except subprocess.TimeoutExpired: child.kill(); child.wait()

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--validator',required=True)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.validator,a.output.resolve()),indent=2,sort_keys=True))
