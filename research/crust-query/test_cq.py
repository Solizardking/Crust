import json,sys,tempfile,subprocess
from pathlib import Path
lib=sys.argv[1]
cq=Path(__file__).with_name('cq.py')
fixtures=[([],None),([0],0),([1,2,3],6),([2**53-1],2**53-1),([0,2**53-1],2**53-1)]
refused=[[2**53-1,1],[-1],[True],[1.5],{},[2**53]]
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'case.json'
    for data,want in fixtures:
        p.write_text(json.dumps(data))
        r=subprocess.run([sys.executable,str(cq),'--library',lib,'add',str(p)],capture_output=True,check=True)
        assert json.loads(r.stdout)==want
    for data in refused:
        p.write_text(json.dumps(data))
        r=subprocess.run([sys.executable,str(cq),'--library',lib,'add',str(p)],capture_output=True)
        assert r.returncode!=0 and not r.stdout
print('5 accepted and 6 out-of-scope cases passed')
