from sbpf import decode, encode
import sys
src,dst=sys.argv[1],sys.argv[2]
h,ins=decode(src)
by={it['slot']:it for it in ins}
for it in ins:
    if it.get('jump'): it['target_obj']=by[it['target']]
off=lambda it: it['slot']*8
B={off(it):it for it in ins}
remove=set()
# dead zero stores overwritten before read, in create and open
for o in list(range(0x140,0x198,8))+list(range(0x420,0x468,8)):
    assert B[o]['c']==0x7a and B[o]['d']==1 and B[o]['i']==0, hex(o)
    remove.add(o)

def is_ldx_r2_then_store(load_off, store_off):
    a,b=B[load_off],B[store_off]
    return a['c']==0x79 and a['d']==2 and b['c']==0x7b and b['d']==10 and b['s']==2

# call argument spills: replace load r2 / store stack / ... / load r6 with load directly into r6
# groups of three
for base in (0xc08, 0xed8, 0xf40):
    # pattern load, store repeated 3 times then reload r6,r7,r8
    pass

# We'll identify by known offsets from disassembly of lp-swapshare.so
# deposit call
# 0xc08 ldxdw r2; 0xc10 stxdw; 0xc18 ldxdw r2; 0xc20 stx; 0xc28 ldxdw r2; 0xc30 stx; 0xc38 ldx r6; 0xc40 ldx r7; 0xc48 ldx r8

def direct_args(load_offs, store_offs, reload_offs, dests):
    for lo, so, ro, dst in zip(load_offs, store_offs, reload_offs, dests):
        ld=B[lo]; st=B[so]; rl=B[ro]
        assert ld['d']==2 and st['c']==0x7b and st['s']==2 and rl['c']==0x79 and rl['d']==dst, (hex(lo), hex(so), hex(ro))
        # move the load to destination register
        ld['d']=dst
        remove.add(so); remove.add(ro)

direct_args([0xc08,0xc18,0xc28],[0xc10,0xc20,0xc30],[0xc38,0xc40,0xc48],[6,7,8])
direct_args([0xed8,0xee8,0xef8],[0xee0,0xef0,0xf00],[0xf08,0xf10,0xf18],[6,7,8])
direct_args([0xf40,0xf50,0xf60],[0xf48,0xf58,0xf68],[0xf70,0xf78,0xf80],[6,7,8])
# swap protocol muldiv: first arg loaded from stack
assert B[0x1300]['c']==0x79 and B[0x1300]['d']==2 and B[0x1300]['s']==10
B[0x1300]['d']=6
assert B[0x1308]['c']==0x7b and B[0x1330]['c']==0x79 and B[0x1330]['d']==6
remove.update([0x1308,0x1330])
direct_args([0x1310,0x1320],[0x1318,0x1328],[0x1338,0x1340],[7,8])

# second swap muldiv args
assert B[0x1390]['c']==0x79 and B[0x1390]['d']==2
B[0x1390]['d']=6
remove.update([0x1398,0x13d8])
assert B[0x13a0]['c']==0x79 and B[0x13a0]['d']==2 and B[0x13a0]['s']==10
B[0x13a0]['d']=7
remove.update([0x13a8,0x13e0])
# computed r2 stored then loaded to r8: replace store with mov r8,r2 and remove reload
assert B[0x13d0]['c']==0x7b and B[0x13d0]['s']==2
B[0x13d0]['c']=0xbf; B[0x13d0]['d']=8; B[0x13d0]['s']=2; B[0x13d0]['o']=0; B[0x13d0]['i']=0
assert B[0x13e8]['c']==0x79 and B[0x13e8]['d']==8
remove.add(0x13e8)

new=[it for it in ins if off(it) not in remove]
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
print('removed', len(remove), 'size', len(blob))
