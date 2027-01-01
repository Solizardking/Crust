from sbpf import decode, encode
import sys
src, dst = sys.argv[1], sys.argv[2]
h, ins = decode(src)
by_slot = {it['slot']: it for it in ins}
for it in ins:
    if it.get('jump'):
        it['target_obj'] = by_slot.get(it['target'])
        assert it['target_obj'] is not None, it
off = lambda it: it['slot']*8
B = {off(it): it for it in ins}
def I(c,d=0,s=0,o=0,i=0):
    return {'c':c,'d':d,'s':s,'o':o,'i':i,'slot':0,'wide':False,'hi':0,'target':None,'jump':False}
# sanity
assert B[0x0]['c']==0xbf and B[0x0]['d']==4
assert B[0x98]['c']==0x07 and B[0xa0]['c']==0x79 and B[0xa0]['s']==4
assert B[0xb0]['c']==0x07 and B[0xb8]['s']==4
assert B[0x288]['c']==0x07 and B[0x290]['s']==4
assert B[0x338]['c']==0x07 and B[0x338]['d']==4
remove = {0x0, 0x98, 0xb0, 0x288}
new=[]
for it in ins:
    o=off(it)
    if o in remove: continue
    if o==0xa0: it['s']=1; it['o']=0xa300-0x10000
    if o==0xb8: it['s']=1; it['o']=0xa308-0x10000
    if o==0x290: it['s']=1; it['o']=0xa310-0x10000
    if o==0x338:
        new.append(I(0xbf,4,1))          # mov64 r4, r1
        it['i']=0x7a80                    # add64 r4, 0x7a80
    new.append(it)
kept=set(id(x) for x in new)
for it in new:
    if it.get('jump'):
        assert id(it['target_obj']) in kept, hex(off(it))
slot=0
for it in new:
    it['slot']=slot; slot += 2 if it['c']==0x18 else 1
for it in new:
    if it.get('jump'): it['target']=it['target_obj']['slot']
blob=encode(h,new)
open(dst,'wb').write(blob)
print('size',len(blob))
