"""Ordinary synthetic cache/tensor arithmetic only; no real model or GPU."""
import hashlib, importlib.util, itertools, json, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# Explicit repo path may be used in a reviewer workspace.
if len(sys.argv) == 2:
    ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
from compiler.interp import call, load_module
from compiler.version import compiler_sha256
source = HERE / 'cache_budget.crust'
module = load_module(source.read_text())
with tempfile.TemporaryDirectory() as work:
    emitted = Path(work) / 'generated.py'
    subprocess.run([sys.executable, str(ROOT / 'crust'), 'compile', str(source), '--target', 'python', '--out', str(emitted)], check=True, stdout=subprocess.DEVNULL)
    spec = importlib.util.spec_from_file_location('generated', emitted)
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    rows=[]
    def check(name, expected, *args):
        a=call(module,name,*args); b=getattr(g,name)(*args)
        if a!=expected or b!=expected: raise AssertionError((name,args,expected,a,b))
        rows.append([name,list(args),expected])
    for budget in (0,1,4,16,64,1024):
        for used in range(min(budget,16)+1):
            for count in (0,1,2,4,8,16):
                check('cache_fits',used+count<=budget,budget,used,count)
                check('cache_add',used+count if used+count<=budget else used,budget,used,count)
                check('cache_remove',max(0,used-count) if count<=used else used,used,count)
                check('cache_available',budget-used,budget,used)
    for a,b,wa,wb in itertools.product(range(8),repeat=4):
        check('weighted_pair',a*wa+b*wb,a,b,wa,wb)
    sha=lambda v:hashlib.sha256(v).hexdigest()
    print(json.dumps({'schema':'crust/inference-m0/v1','scope':'fictional bounded cache and integer pairs only','compiler_sha256':compiler_sha256(),'source_sha256':sha(source.read_bytes()),'generated_python_sha256':sha(emitted.read_bytes()),'reference_cases':len(rows),'backend_comparisons':2*len(rows),'mismatches':0,'fixture_sha256':sha(json.dumps(rows,separators=(',',':')).encode()),'cuda':'not_run','model_inference':'not_run','proof':'not_run'},indent=2,sort_keys=True))
