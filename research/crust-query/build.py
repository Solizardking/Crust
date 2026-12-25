"""Build CQ's native arithmetic adapter using the existing pinned host prototype."""
import argparse, os, subprocess,sys,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--zig',required=True,type=Path);p.add_argument('--out',required=True,type=Path)
a=p.parse_args();zig=a.zig.resolve();out=a.out.resolve()
assert subprocess.check_output([str(zig),'version'],text=True).strip()=='0.15.2'
here=Path(__file__).resolve().parent;repo=here.parents[1];host=here.parent/'llvm-host'
with tempfile.TemporaryDirectory(prefix='cq-build-') as d:
    root=Path(d);env=dict(os.environ,PYTHONPATH=str(repo),ZIG_GLOBAL_CACHE_DIR=str(root/'global'),ZIG_LOCAL_CACHE_DIR=str(root/'local'))
    def run(*args):subprocess.run([str(x) for x in args],check=True,cwd=root,env=env)
    run(sys.executable,host/'lower.py',host/'checked_add.crust',root/'crust.ll')
    run(zig,'cc','-target','x86_64-linux-gnu','-O3','-flto=thin','-fPIC','-g0','-c','crust.ll','-o','crust.bc')
    run(zig,'c++','-target','x86_64-linux-gnu','-O3','-flto=thin','-fPIC','-g0','-c',here/'batch.cc','-o','batch.bc')
    run(zig,'ld.lld','-m','elf_x86_64','-shared','--strip-debug','crust.bc','batch.bc','-o',out)
