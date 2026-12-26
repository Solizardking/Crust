"""Replay model-only predicates in the repository's Crust interpreter."""
import itertools, pathlib, sys
from compiler import interp
HERE=pathlib.Path(__file__).resolve().parent
m=interp.load_module((HERE/"wallet_policy.crust").read_text())
n=0
for network in (0,1,2,3,2**64-1):
    for a,b,c,d in itertools.product([False,True],repeat=4):
        assert interp.call(m,"allow_preview",network,a,b,c,d)==(network in (1,2) and a and b and not c and not d)
        n+=1
vals=(0,1,199,200,319,320,321,2**64-1)
for x,y,w,h in itertools.product(vals,repeat=4):
    want=x<320 and y<200 and w>0 and h>0 and x+w<=320 and y+h<=200
    assert interp.call(m,"fits_viewport",x,y,w,h)==want,(x,y,w,h)
    n+=1
print(f"{n} scoped model checks passed")
