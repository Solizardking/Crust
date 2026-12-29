"""Compare wrapper-built and directly built programs using identical benign local VM workloads.

Every run also emits the #896 Grand Prix evidence record (see
grand-prix/evidence_contract.py): matched-workload cases with the contract's
negative controls, DX timing, SDK gate results and Blood parity markers.
The record is validated fail-closed before anything is written; a missing
field or a workload-identity mismatch rejects the run and no receipt is
produced.
"""
from pathlib import Path
import argparse,importlib.util,json,subprocess,sys,tempfile,time
from dataclasses import asdict
from importlib.metadata import version


def _load_evidence_contract():
    path=Path(__file__).resolve().parent/'grand-prix'/'evidence_contract.py'
    spec=importlib.util.spec_from_file_location('evidence_contract',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

EC=_load_evidence_contract()
WORKLOAD_IDS={'starter':'agent-budget','escrow':'escrow','swap':'amm','lending':'fictional-lending'}
BLOOD_PARITY=EC.blood_parity_not_applicable(
    'Blood has no sBPF program target for account-program workloads; the Blood '
    'comparison in this repo covers only the shared scalar subset '
    '(research/solana-dx/blood-common.py) and reports its own receipt there. '
    'No Blood CU figure is attached to this workload.')
INDEPENDENT_REPLAY=EC.independent_replay_not_run(
    'no reviewer distinct from the implementation author has rerun this exact '
    'head yet; per #896 a result is not independently reproduced until that occurs')
SDK_GATES=EC.sdk_gates_not_run(
    'runtime_replay.py exercises VM workloads only; SDK gate results are '
    'reported by grand-prix/sdk_examples.py')


def evidence_cases(build,kind,typ):
    """Run the canonical case set for one workload on a fresh local VM and
    return contract-shaped case rows (positives, negative controls, and
    honestly-marked not-applicable cases)."""
    from crust_sdk import LocalVm
    vm=LocalVm(build);app=vm.app;owner=vm.wallet('owner');other=vm.wallet('other')
    cases=[]
    def ix(name,accounts,args=None):return app.instruction(name,accounts,args or {})
    def state(account,wallets):
        try:data=vm.data(account).hex()
        except Exception:data=None
        return {'account_data':data,'lamports':{w:vm.lamports(w) for w in wallets}}
    def record(name,kind_,expect,case_ixs,account,wallets,setup=(),expected_output=None,actual=None,reason=None):
        for tx in setup:
            r=vm.send(*tx);assert r.ok,(kind,name,'setup',r.error)
        pre=state(account,wallets)
        if expect=='not_applicable':
            cases.append({'name':name,'kind':kind_,'actual_status':'not_applicable',
                          'reason':reason,'cu':None,'pre_state':None,'post_state':None,'logs':[]})
            return None
        r=vm.send(*case_ixs);post=state(account,wallets)
        case={'name':name,'kind':kind_,'actual_status':'accepted' if r.ok else 'rejected',
              'cu':r.units,'pre_state':pre,'post_state':post,'logs':list(r.logs)}
        if expect=='accepted':
            assert r.ok,(kind,name,r.error)
            case['expected_output']=expected_output
            case['actual_output']=actual()
        else:
            assert not r.ok,(kind,name,'negative control was accepted')
            case['state_unchanged']=pre==post
            if r.error:case['error']=r.error
        cases.append(case);return r
    def read(account,*fields):
        row=vm.read(typ,account);return {f:row[f] for f in fields}
    if kind=='starter':
        account=vm.address('record')
        record('open','positive','accepted',
               [app.create(typ,account,payer=owner),ix('open',{'budget':account,'owner':owner},{'agent':other,'limit':100})],
               account,(owner,other),expected_output={'spent':0,'limit':100},
               actual=lambda:read(account,'spent','limit'))
        record('spend','positive','accepted',
               [ix('spend',{'budget':account,'agent':other},{'amount':25})],
               account,(owner,other),expected_output={'spent':25},
               actual=lambda:read(account,'spent'))
        record('spend_over_limit','negative_control','rejected',
               [ix('spend',{'budget':account,'agent':other},{'amount':76})],account,(owner,other))
        record('wrong_agent','negative_control','rejected',
               [ix('spend',{'budget':account,'agent':owner},{'amount':1})],account,(owner,other))
    elif kind=='escrow':
        a1,a2,a3,a4=(vm.address(n) for n in ('record','deal-b','deal-c','deal-d'))
        def open_ix(account,amount):
            return [app.create(typ,account,payer=owner),ix('open',{'deal':account,'buyer':owner},{'seller':other,'amount':amount})]
        record('initialize','positive','accepted',open_ix(a1,1000000),a1,(owner,other),
               expected_output={'amount':1000000,'buyer':owner,'seller':other},
               actual=lambda:read(a1,'amount','buyer','seller'))
        before=vm.lamports(other)
        record('release','positive','accepted',
               [ix('release',{'deal':a1,'buyer':owner,'seller':other})],a1,(owner,other),
               expected_output={'seller_lamports_delta':1000000},
               actual=lambda:{'seller_lamports_delta':vm.lamports(other)-before})
        record('duplicate_release','negative_control','rejected',
               [ix('release',{'deal':a1,'buyer':owner,'seller':other})],a1,(owner,other))
        record('refund','positive','accepted',
               [ix('refund',{'deal':a2,'seller':other,'buyer':owner})],a2,(owner,other),
               setup=[open_ix(a2,500000)],
               expected_output={'account_closed':True},
               actual=lambda:{'account_closed':len(vm.data(a2))==0})
        record('wrong_authority','negative_control','rejected',
               [ix('release',{'deal':a3,'buyer':other,'seller':other})],a3,(owner,other),
               setup=[open_ix(a3,1000)])
        record('insufficient_balance','negative_control','rejected',open_ix(a4,10**12),a4,(owner,other))
    elif kind=='swap':
        account=vm.address('record')
        def model(x,y,amount):
            net=amount-(amount*3)//1000
            return (net*y)//(x+net)
        record('create','positive','accepted',
               [app.create(typ,account,payer=owner),ix('create',{'pool':account,'owner':owner},{'x':1000,'y':1000})],
               account,(owner,other),expected_output={'x':1000,'y':1000},
               actual=lambda:read(account,'x','y'))
        record('swap_x_for_y','positive','accepted',
               [ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':100,'minimum':1})],
               account,(owner,other),expected_output={'x':1100,'y':910},
               actual=lambda:read(account,'x','y'))
        record('swap_y_for_x','positive','not_applicable',[],account,(owner,other),
               reason='The pinned swap_pool template exposes only swap_x_for_y; no '
                      'y-to-x instruction exists, so this contract case cannot be '
                      'matched by this implementation.')
        record('swap_rounding_boundary','positive','accepted',
               [ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':7,'minimum':1})],
               account,(owner,other),expected_output={'x':1107,'y':905},
               actual=lambda:read(account,'x','y'))
        record('zero_input','negative_control','rejected',
               [ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':0,'minimum':0})],account,(owner,other))
        record('overflow','negative_control','rejected',
               [ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':2**64-1,'minimum':1})],account,(owner,other))
        record('slippage_rejection','negative_control','rejected',
               [ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':100,'minimum':model(1107,905,100)+1})],account,(owner,other))
    else:
        account=vm.address('record')
        record('open','positive','accepted',
               [app.create(typ,account,payer=owner),ix('open',{'book':account,'owner':owner})],
               account,(owner,other),expected_output={'supplied':0,'borrowed':0},
               actual=lambda:read(account,'supplied','borrowed'))
        record('deposit','positive','accepted',
               [ix('supply',{'book':account,'owner':owner},{'amount':100})],
               account,(owner,other),expected_output={'supplied':100,'borrowed':0},
               actual=lambda:read(account,'supplied','borrowed'))
        record('borrow','positive','accepted',
               [ix('borrow',{'book':account,'owner':owner},{'amount':25})],
               account,(owner,other),expected_output={'supplied':100,'borrowed':25},
               actual=lambda:read(account,'supplied','borrowed'))
        record('repay','positive','accepted',
               [ix('repay',{'book':account,'owner':owner},{'amount':10})],
               account,(owner,other),expected_output={'supplied':100,'borrowed':15},
               actual=lambda:read(account,'supplied','borrowed'))
        record('withdraw','positive','accepted',
               [ix('withdraw',{'book':account,'owner':owner},{'amount':20})],
               account,(owner,other),expected_output={'supplied':80,'borrowed':15},
               actual=lambda:read(account,'supplied','borrowed'))
        record('insufficient_collateral','negative_control','rejected',
               [ix('borrow',{'book':account,'owner':owner},{'amount':1000})],account,(owner,other))
        record('overflow','negative_control','rejected',
               [ix('supply',{'book':account,'owner':owner},{'amount':2**64-1})],account,(owner,other))
        record('invalid_price','negative_control','not_applicable',[],account,(owner,other),
               reason='The fictional lending book has no price input: no instruction '
                      'in lending_book.crust accepts a price, so an invalid-price '
                      'control cannot be exercised against this workload.')
    return cases


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();repo=a.repo.resolve();sys.path[:0]=[str(repo/'sdk/python'),str(repo)]
    from crust_sdk import Build, LocalVm
    root=Path(__file__).resolve().parent
    specs={'starter':('agent_budget','Budget'), 'escrow':('escrow','Deal'),'swap':('swap_pool','Pool'),'lending':('lending_book','Book')}
    report={}
    def load(folder,name):
        return Build(name,(folder/f'{name}.crust').read_text(),(folder/'build'/f'{name}.so').read_bytes(),json.loads((folder/'build'/f'{name}.idl.json').read_text()),receipt=json.loads((folder/'build'/f'{name}.proof.json').read_text()))
    def workload(build,kind,typ):
        vm=LocalVm(build);app=vm.app;owner=vm.wallet('owner');other=vm.wallet('other');account=vm.address('record');rows=[]
        def send(label,*ix):
            r=vm.send(*ix);assert r.ok, (kind,label,r.error); rows.append({'step':label,'status':'accepted','cu':r.units,'account_hex':vm.data(account).hex(),'owner_lamports':vm.lamports(owner),'other_lamports':vm.lamports(other)})
        def ix(name,accounts,args=None):return app.instruction(name,accounts,args or {})
        if kind=='starter':
            send('open',app.create(typ,account,payer=owner),ix('open',{'budget':account,'owner':owner},{'agent':other,'limit':100}));send('spend',ix('spend',{'budget':account,'agent':other},{'amount':25}));assert vm.read(typ,account)['spent']==25
        elif kind=='escrow':
            send('open',app.create(typ,account,payer=owner),ix('open',{'deal':account,'buyer':owner},{'seller':other,'amount':1000000}));before=vm.lamports(other);send('release',ix('release',{'deal':account,'buyer':owner,'seller':other}));assert vm.lamports(other)-before==1000000
        elif kind=='swap':
            send('create',app.create(typ,account,payer=owner),ix('create',{'pool':account,'owner':owner},{'x':1000,'y':1000}));send('swap',ix('swap_x_for_y',{'pool':account,'trader':other},{'amount':100,'minimum':1}));d=vm.read(typ,account);assert d['x']==1100 and d['y']==910
        else:
            send('open',app.create(typ,account,payer=owner),ix('open',{'book':account,'owner':owner}));
            for name,amount in [('supply',100),('borrow',25),('repay',10),('withdraw',20)]:send(name,ix(name,{'book':account,'owner':owner},{'amount':amount}))
            d=vm.read(typ,account);assert d['supplied']==80 and d['borrowed']==15
        return rows
    try:
        source_revision=subprocess.run(['git','-C',str(repo),'rev-parse','HEAD'],check=True,capture_output=True,text=True).stdout.strip()
    except Exception:
        source_revision='unknown'
    try:
        compiler_version=subprocess.run([sys.executable,str(repo/'crust'),'--version'],check=True,capture_output=True,text=True).stdout.strip()
    except Exception:
        compiler_version='crust (unversioned checkout)'
    runtime_version='LiteSVM solders '+version('solders')
    evidence=[]
    with tempfile.TemporaryDirectory(prefix='crust-dx-') as tmp:
        tmp=Path(tmp)
        for kind,(name,typ) in specs.items():
            w=tmp/(kind+'-wrapper'); direct=tmp/(kind+'-direct');direct.mkdir()
            started=time.perf_counter()
            subprocess.run([sys.executable,str(root/'quickstart.py'),kind,str(w),'--repo',str(repo)],check=True,stdout=sys.stderr)
            setup_seconds=round(time.perf_counter()-started,3)
            src=w/f'{name}.crust'; (direct/src.name).write_bytes(src.read_bytes());subprocess.run([sys.executable,str(repo/'crust'),'program',str(direct/src.name),'--out-dir',str(direct/'build')],cwd=repo,check=True,stdout=sys.stderr)
            x,y=load(w,name),load(direct,name);assert x.elf==y.elf and x.idl==y.idl;assert x.receipt['status']==y.receipt['status']=='proved'
            xr,yr=workload(x,kind,typ),workload(y,kind,typ);assert xr==yr
            report[kind]={'elf_bytes':len(x.elf),'sha256':x.sha256,'rules':len(x.receipt['rules']),'byte_identical':True,'matched_steps':len(xr),'cu_wrapper':[r['cu'] for r in xr],'cu_direct':[r['cu'] for r in yr],'steps':[r['step'] for r in xr]}
            cases=evidence_cases(x,kind,typ)
            evidence.append(EC.workload_record(
                workload_id=WORKLOAD_IDS[kind],
                implementation='crust (wrapper and direct builds; byte-identical ELFs, matched steps)',
                source_revision=source_revision,compiler_version=compiler_version,
                runtime_version=runtime_version,
                build_command=f'python3 research/solana-dx/quickstart.py {kind} <out> --repo . ; python3 crust program {name}.crust --out-dir <build>',
                replay_command='python3 research/solana-dx/runtime_replay.py --repo . --out <receipt.json>',
                elf_sha256=x.sha256,elf_bytes=len(x.elf),cases=cases,
                dx_timing=EC.dx_timing_not_run(setup_seconds=setup_seconds,failures=0),
                sdk_gates=SDK_GATES,blood_parity=BLOOD_PARITY,
                proof_scope={'status':x.receipt['status'],
                             'rule_names':[f"{r['instruction']}: {r['rule']}" for r in x.receipt['rules']],
                             'solver':'z3 '+version('z3-solver'),
                             'toolchain':x.receipt.get('toolchain'),
                             'artifact_sha256':x.sha256,
                             'scope':'written-rule proofs over the Crust model from the compiler receipt; model-level, not a proof about any other binary'},
                independent_replay=INDEPENDENT_REPLAY))
    document=EC.evidence_document(evidence)
    reasons=EC.validate_evidence(document)
    if reasons:
        for reason in reasons:print('evidence contract: REJECTED: '+reason,file=sys.stderr)
        print('evidence contract: run rejected; no receipt written',file=sys.stderr)
        return 1
    a.out.write_text(json.dumps({'schema':'crust-dx/local-vm/v1','runtime':runtime_version,'z3':version('z3-solver'),'scope':'identical benign local test workloads; wrapper versus direct Crust only; no Anchor/Blood comparison, no live network, no signature verification','results':report,'grand_prix_evidence':document},indent=2)+'\n')
    return 0
if __name__=='__main__':sys.exit(main())
