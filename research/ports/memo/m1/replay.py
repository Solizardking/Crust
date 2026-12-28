"""Ordinary two-byte fictional text record: exact Crust artifact and local VM."""
import hashlib
import json
from pathlib import Path
from crust_sdk.programs import prove
from crust_sdk.vm import LocalVm
from solders import __version__ as solders_version

HERE = Path(__file__).resolve().parent

def replay():
    build = prove(HERE/'memo_scalar.crust')
    vm = LocalVm(build)
    label = vm.address('fictional text record')
    units = []
    count = 0
    for cp in range(128, 2048):
        a,b=chr(cp).encode('utf-8')
        vm._put(label, vm.app.reserve('TextRecord'), bytes(vm.app.space('TextRecord')), vm.app.program_id)
        got=vm.send(vm.app.instruction('initialize',{'record':label},{'a':a,'b':b}))
        assert got.ok and vm.read('TextRecord',label)=={'first':a,'second':b}
        count+=1
        units.append(got.units)
    proof=dict(build.receipt)
    proof.pop('seconds',None)
    return {'proof':proof,'local_vm':{'solders':solders_version,'ordinary_scalars':count,'min_cu':min(units),'max_cu':max(units)},'scope':'Fictional two-byte record, Crust ABI only; no SPL Memo ABI, logs, signer-list semantics or deployment.'}

if __name__=='__main__': print(json.dumps(replay(),sort_keys=True,indent=2))
