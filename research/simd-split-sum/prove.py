import json
from z3 import *
# SMT checks are mathematical lemmas about the lane count and integer identity,
# not proofs of the host machine code or of a complete array compiler.
results = {}
def prove(name, assumptions, proposition):
    s = Solver(); s.add(*assumptions, Not(proposition)); result=s.check(); results[name]=str(result); assert result == unsat, (name,result)
x=BitVec('x',32); lo=ZeroExt(16,Extract(15,0,x)); hi=ZeroExt(16,Extract(31,16,x))
prove('u32_decomposition',[],x == lo + (hi << 16))
n, l, h, digit = Ints('n l h digit')
prove('u32_lane_inductive_step',[n>=0,n<65536,l>=0,l<=n*65535,digit>=0,digit<=65535],And(l+digit<2**32,l+digit<=(n+1)*65535))
prove('tile_reconstruction_fits_u64',[l>=0,h>=0,l<=65536*65535*8,h<=65536*65535*8],l+65536*h<=2**64-1)
prove('safe_global_sum',[n>=0,n<=2**32+1,l>=0,l<=n*(2**32-1)],l<=2**64-1)
s=Solver();s.add(n==65538,l==n*65535,l>2**32-1);assert s.check()==sat;results['oversized_lane_negative_control']='sat'
print(json.dumps({'solver':get_version_string(),'results':results},indent=2))
