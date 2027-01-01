from sbpf import decode, encode
import sys
src,dst=sys.argv[1],sys.argv[2]
h, ins = decode(src)
by_slot={it['slot']:it for it in ins}
for it in ins:
    if it.get('jump'):
        it['target_obj']=by_slot[it['target']]
off=lambda it: it['slot']*8
B={off(it):it for it in ins}
def I(c,d=0,s=0,o=0,i=0,wide=False,hi=0):
    return {'c':c,'d':d,'s':s,'o':o,'i':i,'slot':0,'wide':wide,'hi':hi,'target':None,'jump':False,'target_obj':None}
def lddw(d,val):
    lo=val & 0xffffffff; hi=(val>>32)&0xffffffff
    if lo>=2**31: lo-=2**32
    if hi>=2**31: hi-=2**32
    return I(0x18,d,0,0,lo,True,hi)
def jump(c,d,s,i,target):
    x=I(c,d,s,0,i); x['jump']=True; x['target_obj']=target; return x

FLAG=-0x68
# checks
assert B[0x10c8]['c']==0x5d and off(B[0x10c8]['target_obj'])==0x1558
assert B[0x15a0]['c']==0x18
assert B[0x1558]['c']==0x79
err3=B[0x1a40]
assert err3['c']==0xb7 and err3['i']==3

# flag init at start
init=I(0x7a,10,0,FLAG,0)  # stdw [r10-0x68], 0

# swap_b discriminator check, placed where swap_b body was
chk_ld=lddw(3, (-0x5ddb7f9997b53655) & ((1<<64)-1))
# rebuild from original instruction to be exact
orig=B[0x15a0]
chk_ld=lddw(3, (orig['i'] & 0xffffffff) | ((orig['hi'] & 0xffffffff)<<32))
chk_jne=jump(0x5d,2,3,0,err3)

# swap fields routine pieces
def swap_fields():
    return [
        I(0x79,2,1,0x88), I(0x79,3,1,0x90), I(0x7b,1,3,0x88), I(0x7b,1,2,0x90),
        I(0x79,2,1,0xa0), I(0x79,3,1,0xa8), I(0x7b,1,3,0xa0), I(0x7b,1,2,0xa8),
    ]
set_flag=I(0x7a,10,0,FLAG,1)
ja_body=jump(0x05,0,0,0,B[0x10d0])

# restore routine
rst_ld=I(0x79,5,10,FLAG)
rst_skip_exit=I(0x95)
rst_jeq=jump(0x15,5,0,0,rst_skip_exit)
rst= [rst_ld, rst_jeq] + swap_fields() + [rst_skip_exit]

# redirect swap_a discriminator mismatch
B[0x10c8]['target_obj']=chk_ld

# layout failures of swap_a that went to swap_b -> error 3
for o in (0x1078,0x1088,0x1098,0x10a8):
    assert off(B[o]['target_obj'])==0x1558, hex(o)
    B[o]['target_obj']=err3

# success exit of swap_a: exit at 0x1550
assert B[0x1550]['c']==0x95

# error stubs reachable from swap body
stubs=[]
for o in range(0x1a40,0x1cd0,0x10):
    stubs.append(B[o+8])
    assert B[o+8]['c']==0x95, hex(o)

new=[]
removed=set(range(0x1558,0x1a40))
for it in ins:
    o=off(it)
    if o in removed:
        continue
    if o==0:
        new.append(init)
    new.append(it)
    if o==0x1550:
        # replace exit with call restore? we'll replace the exit instruction itself
        pass

# replace exits: success exit and stub exits become calls to restore
def call_to(target):
    x=I(0x05,0,0,0,0); x['jump']=True; x['target_obj']=target; return x

out=[]
for it in new:
    o=off(it)
    if o==0x1550 or (0x1a48<=o<0x1cd0 and it['c']==0x95 and (o-0x1a48)%0x10==0):
        out.append(call_to(rst_ld))
    else:
        out.append(it)
out += [chk_ld, chk_jne] + swap_fields() + [set_flag, ja_body] + rst

kept=set(id(x) for x in out)
for it in out:
    if it.get('jump'):
        assert it['target_obj'] is not None and id(it['target_obj']) in kept, (hex(off(it)), hex(it['c']))
slot=0
for it in out:
    it['slot']=slot; slot += 2 if it['c']==0x18 else 1
for it in out:
    if it.get('jump'):
        it['target']=it['target_obj']['slot']
blob=encode(h,out)
open(dst,'wb').write(blob)
print('size', len(blob))
