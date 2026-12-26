import sys,pathlib,hashlib,json,random,itertools,re
here=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(here/"pinned"))
from host import Interpreter,CrustTrap
parser=Interpreter((here/"json_profile.crust").read_text())
sha=Interpreter((here/"sha256.crust").read_text())
def check(t):
    try:return parser.call("json_check",t,[0]*99,[0]*3072)==1
    except CrustTrap:return False
def digest(t):
    h=[0]*8
    assert sha.call("sha256",t,h,[0]*64,[0]*64)==1
    return "".join(f"{v:08x}" for v in h)
def oracle(t):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("duplicate")
            d[k]=v
        return d
    def parse_int(s):
        if not re.fullmatch("0|[1-9][0-9]*",s) or int(s)>2**64-1:raise ValueError("integer")
        return int(s)
    def bad(s):raise ValueError(s)
    if not 0<len(t)<=32768 or any(c>126 or c==92 for c in t):return False
    try:
        v=json.loads(t.decode("ascii"),object_pairs_hook=pairs,parse_int=parse_int,parse_float=bad,parse_constant=bad)
        def walk(x,depth=0,keys=0):
            if type(x) in (list,dict):
                depth+=1
                if depth>32:raise ValueError("depth")
                if type(x)==dict:
                    keys+=len(x)
                    if keys>1024:raise ValueError("key bound")
                    for a in x.values():walk(a,depth,keys)
                else:
                    for a in x:walk(a,depth,keys)
        walk(v)
        return True
    except (ValueError,UnicodeError,RecursionError):return False
rng=random.Random(20261225)
valid=[b'{}',b'[]',b'null',b'true',b'false',b'0',b'18446744073709551615',b'[[[]],{"x":0}]',b'{"a":{"x":1},"b":{"x":2}}',b'['*32+b'0'+b']'*32]
bad=[b'',b' ',b'01',b'1.0',b'1e0',b'-1',b'18446744073709551616',b'{"a":1,"a":2}',b'{"a":1,}',b'[1,]',b'{"a":}',b'{]',b'[}',b'{"a":{"x":1,"x":2}}',b'"a\\n"',b'"\xc3\xa9"',b'['*33+b'0'+b']'*33,b'\t'*32769,b'true false',b'[,,]',b'{"a":1,"b":',b'{"a":1}x']
# independent synthetic data both valid and deliberately corrupted
for _ in range(300):
    x={"a":rng.randrange(2**64),"b":[rng.randrange(100000),True,None,{"s":"inert:fixture"}]}
    t=json.dumps(x,separators=(",",":")).encode()
    valid.append(t)
    j=rng.randrange(len(t));bad.append(t[:j]+bytes([rng.randrange(128)])+t[j+1:])
rows=[]
for t in valid+bad:
    a,b=check(t),oracle(t)
    assert a==b,(t,a,b)
    rows.append([hashlib.sha256(t).hexdigest(),a])
known={b"": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",b"abc":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq":"248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"}
hashes=[]
for t,w in known.items():
    got=digest(t);assert got==w==hashlib.sha256(t).hexdigest()
    hashes.append([len(t),got])
for n in [1,7,55,56,57,63,64,65,119,120,127,128,129,255,256,511,1024,4096]:
    t=rng.randbytes(n);got=digest(t);assert got==hashlib.sha256(t).hexdigest(),n
    hashes.append([n,got])
# Original fixture file contains metadata and a negative signed number. Check
# each record's canonical serialization, using Python explicitly as serializer.
raw=(here/"mpl02-fixtures.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()=="0b52de2a87412b80bd794c5962b1abea5e98739f0db37611de7865b136b7667c"
f=json.loads(raw)
canonical=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
records=[]
for rec in f["valid_directory"]:
    t=canonical(rec);assert check(t);got=digest(t);assert got==hashlib.sha256(t).hexdigest()
    records.append([rec["agent_id"],got])
directory=canonical(sorted(f["valid_directory"],key=lambda r:r["agent_id"]))
assert check(directory)
root=digest(directory);assert root==hashlib.sha256(directory).hexdigest()=="76bdc118cb3f5c2d2a7291a809a36d6d72eba9cfa335d1224126743f44b16fbf"
invalid=[]
for case in f["invalid_fixtures"]:
    t=canonical(case["record"]);a=check(t);assert a==oracle(t)
    got=digest(t);assert got==hashlib.sha256(t).hexdigest()
    invalid.append([case["case_id"],a,got])
try:sha.call("sha256",b"a"*4097,[0]*8,[0]*64,[0]*64);raise AssertionError("oversize accepted")
except CrustTrap:pass
print(json.dumps({"profile":"bounded-host-json-sha256-v1","json_cases":len(rows),"json_accepted":sum(a for _,a in rows),"json_refused":sum(not a for _,a in rows),"sha_vectors":len(hashes),"sha_oversize_refused":True,"mpl02_valid_records":records,"mpl02_malformed_records":invalid,"mpl02_directory_root":root,"scope":"native parser validates canonical bytes and native hash digests them; Python serializes/sorts and loads original fixture; not full native schema/query replay","sha_outputs":hashes,"json_result_sha256":hashlib.sha256(canonical(rows)).hexdigest(),"source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [here/"json_profile.crust",here/"sha256.crust"]}},indent=2))
