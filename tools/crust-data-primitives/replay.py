"""Independent finite model replay, not a JSON parser or SHA-256 implementation."""
import hashlib,itertools,json,pathlib,random,re
from compiler import interp,codegen_py
here=pathlib.Path(__file__).resolve().parent
source=(here/"bounded_primitives.crust").read_text()
module=interp.load_module(source)
generated=codegen_py.generate_python(module,{})
ns={}
exec(compile(generated,"<generated authored Crust>","exec"),ns)
def call(name,*args):
    try:
        result=interp.call(module,name,*args)
    except interp.CrustTrap:
        try: ns[name](*args)
        except ns["CrustTrap"]: raise interp.CrustTrap("both backends trap")
        else: raise AssertionError("generated backend accepted a trapped input")
    assert ns[name](*args)==result,(name,args)
    return result
n=0
inputs=[b'',b'0',b'1',b'01',b'10',b'1.0',b'1e0',b'-1',b'+1',b' 1',b'1 ',b'18446744073709551615',b'18446744073709551616']
for k in range(4):
    inputs += [bytes(t) for t in itertools.product(b'019e.- ',repeat=k)]
for s in inputs:
    state=0
    for byte in s:state=call("json_uint_step",state,byte)
    assert call("json_uint_accept",state)==bool(re.fullmatch(b'0|[1-9][0-9]*',s)),s
    n+=1
for s in inputs:
    if not re.fullmatch(b'0|[1-9][0-9]*',s):continue
    out=0
    try:
        for byte in s:out=call("json_uint_accumulate",out,byte)
        assert out==int(s)<=2**64-1
    except interp.CrustTrap:
        assert int(s)>2**64-1
    n+=1
rng=random.Random(20261225); mask=2**32-1
values=[0,1,127,128,255,256,mask,mask-1]+[rng.getrandbits(32) for _ in range(512)]
for a,b in zip(values,reversed(values)):
    rot=lambda x,k:((x>>k)|(x<<(32-k)))&mask
    assert call("sha_add32",a,b)==(a+b)&mask
    assert call("xor32",a,b)==a^b
    assert call("sha_small_sigma0",a)==rot(a,7)^rot(a,18)^(a>>3)
    n+=3
print(json.dumps({"checks":n,"source_sha256":hashlib.sha256(source.encode()).hexdigest(),"scope":"scalar lexical state; sha256 word primitives; interpreter and generated Python; no full parser/hash/proof"},indent=2))
