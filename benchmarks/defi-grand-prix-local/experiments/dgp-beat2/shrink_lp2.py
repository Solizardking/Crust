import sys
sys.path.insert(0,'.')
from sbpf import decode, encode
h,ins=decode('lp-shrunk.so')
by={it['slot']:it for it in ins}
for it in ins:
    if it.get('jump'):
        it['target_obj']=by[it['target']]
off=lambda it: it['slot']*8
B={off(it):it for it in ins}
remove=set()
for mov in [0x14a8,0x1558,0x1608,0x1618,0x1628,0x1638,0x1648,0x1658]:
    assert B[mov]['c']==0xb7 and B[mov+8]['c']==0x05
    remove.add(mov); remove.add(mov+8)

def rewrite_ceil_var(base):
    assert B[base]['c']==0x7b and B[base]['s']==2
    assert B[base+8]['c']==0x79 and B[base+8]['d']==2 and B[base+8]['s']==1
    B[base+8]['d']=5
    remove.update([base, base+0x10, base+0x18, base+0x20])
    add=B[base+0x28]; assert add['c']==0x0f and add['s']==3; add['s']=5
    j=B[base+0x30]; assert j['c']==0xad and j['s']==3; j['s']=5
    ld=B[base+0x50]; assert ld['c']==0x79 and ld['d']==3; ld['d']=5
    je=B[base+0x58]; assert je['c']==0x15 and je['d']==3; je['d']=5
    dv=B[base+0x60]; assert dv['c']==0x3f and dv['s']==3; dv['s']=5

rewrite_ceil_var(0xaf8)
base=0x1140
assert B[base]['c']==0x7b and B[base]['s']==2
assert B[base+8]['c']==0xb7 and B[base+8]['d']==2 and B[base+8]['i']==0x2710
B[base+8]['d']=5
remove.update([base, base+0x10, base+0x18, base+0x20, base+0x50])
add=B[base+0x28]; assert add['c']==0x0f and add['s']==3; add['s']=5
j=B[base+0x30]; assert j['c']==0xad and j['s']==3; j['s']=5
je=B[base+0x58]; assert je['c']==0x15 and je['d']==3; je['d']=5
dv=B[base+0x60]; assert dv['c']==0x3f and dv['s']==3; dv['s']=5

loads=[]
for it in ins:
    if it['c']==0x18 and (it['i'] & 0xffffffffffffffff)==0xffffffffffffffff:
        assert it['d']==3
        loads.append(it)
print('minus1', len(loads))
for it in loads:
    it['c']=0x79
    it['d']=3
    it['s']=10
    it['o']=-0x70
    it['i']=0
    it['wide']=False

order=list(ins)
idx={id(it):i for i,it in enumerate(order)}
def survive(it):
    i=idx[id(it)]
    while i < len(order) and off(order[i]) in remove:
        i+=1
    return order[i]

new=[it for it in ins if off(it) not in remove]
init_ld={'c':0x18,'d':0,'s':0,'o':0,'i':-1,'slot':0,'wide':True,'target':None,'jump':False}
init_st={'c':0x7b,'d':10,'s':0,'o':-0x70,'i':0,'slot':0,'wide':False,'target':None,'jump':False}
new=[new[0], init_ld, init_st]+new[1:]
kept=set(id(x) for x in new)
for it in new:
    if it.get('jump'):
        it['target_obj']=survive(it['target_obj'])
        assert id(it['target_obj']) in kept
slot=0
for it in new:
    it['slot']=slot
    slot += 2 if it['c']==0x18 else 1
for it in new:
    if it.get('jump'):
        it['target']=it['target_obj']['slot']
blob=encode(h,new)
open('lp-shrunk2.so','wb').write(blob)
print('size', len(blob), 'removed', len(remove))
