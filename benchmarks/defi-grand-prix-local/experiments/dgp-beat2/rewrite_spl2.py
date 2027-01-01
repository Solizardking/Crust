from sbpf import decode, encode
import sys
src, dst = sys.argv[1], sys.argv[2]
h, ins = decode(src)
by_slot = {it['slot']: it for it in ins}
for it in ins:
    if it.get('jump'):
        it['target_obj'] = by_slot.get(it['target']); assert it['target_obj'] is not None
off = lambda it: it['slot']*8
B = {off(it): it for it in ins}
def I(c,d=0,s=0,o=0,i=0):
    return {'c':c,'d':d,'s':s,'o':o,'i':i,'slot':0,'wide':False,'hi':0,'target':None,'jump':False}
LOADS={0x71,0x69,0x61,0x79}   # ldxb ldxh ldxw ldxdw
STORES={0x72,0x6a,0x62,0x7a,0x73,0x7b}
SHIFT=0x5218
assert B[0]['c']==0xbf and B[0]['d']==4 and B[0]['s']==1
for o in (0x98,0xb0,0x288,0x338):
    assert B[o]['c']==0x07 and B[o]['d']==4, hex(o)
for o in (0xa0,0xb8,0x290):
    assert B[o]['c']==0x79 and B[o]['s']==4, hex(o)
assert B[0x510]['c']==0xb7 and B[0x510]['d']==0 and B[0x510]['i']==0 and B[0x508]['c']==0x85
remove={0x0,0x98,0xb0,0x288,0x510}
new=[I(0x07,1,0,0,SHIFT)]  # add64 r1, 0x5218
adjusted=0
for it in ins:
    o=off(it)
    if o in remove: continue
    if it['c'] in LOADS and it['s']==1:
        it['o']-=SHIFT; adjusted+=1
    if it['c'] in STORES and it['d']==1:
        raise SystemExit('store via r1 at %x'%o)
    if o in (0xa0,0xb8,0x290):
        it['s']=1
        base={0xa0:0xa300,0xb8:0xa308,0x290:0xa310}[o]
        it['o']=base-SHIFT
    if o==0x338:
        new.append(I(0xbf,4,1))            # mov64 r4, r1
        it['i']=0x7a80-SHIFT              # add64 r4, 0x2868
    new.append(it)
print('adjusted r1 accesses', adjusted)
kept=set(id(x) for x in new)
for it in new:
    if it.get('jump'): assert id(it['target_obj']) in kept
slot=0
for it in new:
    it['slot']=slot; slot += 2 if it['c']==0x18 else 1
for it in new:
    if it.get('jump'): it['target']=it['target_obj']['slot']
blob=encode(h,new)
open(dst,'wb').write(blob)
print('size',len(blob))
