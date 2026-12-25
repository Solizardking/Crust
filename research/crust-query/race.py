"""Same-input end-to-end CPU/wall-time harness for a first jq subset."""
import argparse, hashlib, json, random, resource, statistics, subprocess, sys, tempfile,time
from pathlib import Path

def run(cmd):
    r0=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.perf_counter()
    r=subprocess.run(cmd,capture_output=True,check=True,timeout=30)
    wall=time.perf_counter()-t;r1=resource.getrusage(resource.RUSAGE_CHILDREN)
    return json.loads(r.stdout),wall,(r1.ru_utime+r1.ru_stime)-(r0.ru_utime+r0.ru_stime)

p=argparse.ArgumentParser()
p.add_argument('--library',required=True,type=Path)
for name in ('jq','gojq','jaq','bjq','kjq'):p.add_argument('--'+name,type=Path)
p.add_argument('--n',type=int,default=100000);p.add_argument('--rounds',type=int,default=5)
a=p.parse_args()
if not 1<=a.n<=1000000 or not 1<=a.rounds<=20:p.error('bounded workload required')
paths={n:getattr(a,n) for n in ('jq','gojq','jaq','bjq','kjq')}
rng=random.Random(20261225);data=[rng.randrange(10000) for _ in range(a.n)]
with tempfile.TemporaryDirectory(prefix='cq-race-') as d:
    f=Path(d)/'fixture.json';f.write_text(json.dumps(data,separators=(',',':'))+'\n')
    cmds={'cq-hybrid':[sys.executable,str(Path(__file__).with_name('cq.py')),'--library',str(a.library.resolve()),'add',str(f)]}
    for n,path in paths.items():
        if path:cmds[n]=[str(path.resolve()),'add',str(f)]
    out={n:[] for n in cmds}
    for i in range(a.rounds):
        order=list(cmds);random.Random(i).shuffle(order)
        for n in order:
            got,wall,cpu=run(cmds[n])
            if type(got) is not int or got!=sum(data):raise SystemExit(f'{n}: wrong result {got}')
            out[n].append({'wall_ms':wall*1000,'cpu_ms':cpu*1000})
    print(json.dumps({'query':'add','fixture_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'items':a.n,'expected':sum(data),'rounds':a.rounds,
        'implementations':{n:{'median_wall_ms':statistics.median(x['wall_ms'] for x in rows),'median_cpu_ms':statistics.median(x['cpu_ms'] for x in rows),'samples':rows} for n,rows in out.items()},
        'not_run':[n for n,path in paths.items() if not path],
        'scope':'one query, hybrid Python JSON parser/native Crust checked arithmetic; not full jq compatibility'},indent=2))
