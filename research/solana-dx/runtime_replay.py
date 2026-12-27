"""Compare wrapper-built and directly built programs using identical benign local VM workloads."""
from pathlib import Path
import argparse,json,sys,subprocess,tempfile,os
from dataclasses import asdict
from importlib.metadata import version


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
    with tempfile.TemporaryDirectory(prefix='crust-dx-') as tmp:
        tmp=Path(tmp)
        for kind,(name,typ) in specs.items():
            w=tmp/(kind+'-wrapper'); direct=tmp/(kind+'-direct');direct.mkdir()
            subprocess.run([sys.executable,str(root/'quickstart.py'),kind,str(w),'--repo',str(repo)],check=True,stdout=sys.stderr)
            src=w/f'{name}.crust'; (direct/src.name).write_bytes(src.read_bytes());subprocess.run([sys.executable,str(repo/'crust'),'program',str(direct/src.name),'--out-dir',str(direct/'build')],cwd=repo,check=True,stdout=sys.stderr)
            x,y=load(w,name),load(direct,name);assert x.elf==y.elf and x.idl==y.idl;assert x.receipt['status']==y.receipt['status']=='proved'
            xr,yr=workload(x,kind,typ),workload(y,kind,typ);assert xr==yr
            report[kind]={'elf_bytes':len(x.elf),'sha256':x.sha256,'rules':len(x.receipt['rules']),'byte_identical':True,'matched_steps':len(xr),'cu_wrapper':[r['cu'] for r in xr],'cu_direct':[r['cu'] for r in yr],'steps':[r['step'] for r in xr]}
    a.out.write_text(json.dumps({'schema':'crust-dx/local-vm/v1','runtime':'LiteSVM solders '+version('solders'),'z3':version('z3-solver'),'scope':'identical benign local test workloads; wrapper versus direct Crust only; no Anchor/Blood comparison, no live network, no signature verification','results':report},indent=2)+'\n')
if __name__=='__main__':main()
