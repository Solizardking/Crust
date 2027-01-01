from sbpf import decode, encode

h, ins = decode('lp.so')
by_off = {it['slot']*8: it for it in ins}
by_slot = {it['slot']: it for it in ins}
for it in ins:
    if it.get('jump'):
        it['target_obj'] = by_slot[it['target']]

def off(it):
    return it['slot']*8

def I(c,d=0,s=0,o=0,i=0,wide=False,hi=0):
    return {'c':c,'d':d,'s':s,'o':o,'i':i,'slot':0,'wide':wide,'hi':hi,'target':None,'jump':False}

def lddw(d, val):
    lo = val & 0xffffffff
    hi = (val >> 32) & 0xffffffff
    if lo >= 2**31: lo -= 2**32
    if hi >= 2**31: hi -= 2**32
    return I(0x18, d, 0, 0, lo, True, hi)

# ranges
pre = [it for it in ins if off(it) < 0x500]
layout = [it for it in ins if 0x500 <= off(it) < 0x580]  # through ix len load, before len compare
# length compare is 0x578 jne
checks = [it for it in ins if 0x5a0 <= off(it) <= 0x788]
initial_tail = [it for it in ins if 0x790 <= off(it) < 0xa10]
deposit_tail = [it for it in ins if 0xca0 <= off(it) < 0x1028]
redeem_tail = [it for it in ins if 0x12b8 <= off(it) < 0x14d0]
rest = [it for it in ins if off(it) >= 0x14d0]

# layout includes length compare at end? 0x578 is jne length. We'll rebuild length checks.
layout_core = [it for it in ins if 0x500 <= off(it) < 0x578]
# 0x570 loads length, 0x578 compares. keep load, replace compare.
assert off(layout_core[-1]) == 0x570

swap = by_off[0x14d0]
err = by_off[0x1ea0]  # maybe not

# length checks
len_ok = None
j20 = I(0x15, 2, 0, 0, 0x20); j20['jump']=True
j18 = I(0x15, 2, 0, 0, 0x18); j18['jump']=True
j10 = I(0x15, 2, 0, 0, 0x10); j10['jump']=True
ja_swap = I(0x05); ja_swap['jump']=True; ja_swap['target_obj']=swap
# jeq opcode 0x15 is jeq imm
assert j20['c']==0x15

# store discriminator
load_disc = I(0x79, 2, 1, 0x79e0)
store_disc = I(0x7b, 10, 2, -0x40)

# dynamic program id loads
prog_offs = {0x7a00, 0x7a08, 0x7a10, 0x7a18}
new_checks=[]
for it in checks:
    if it['c']==0x79 and it['s']==1 and it['o'] in prog_offs and it['d']==3:
        delta = it['o'] - 0x7a00
        new_checks.append(I(0x79, 9, 1, 0x79d8))  # ix len
        new_checks.append(I(0xbf, 4, 1))          # mov r4, r1
        new_checks.append(I(0x0f, 4, 9))          # add r4, r9
        ld = I(0x79, 3, 4, 0x79e0 + delta)
        new_checks.append(ld)
    else:
        new_checks.append(it)

# dispatch
load_saved = I(0x79, 2, 10, -0x40)
# discriminators
D_INIT=0xd4317a903c061b3b
D_DEP=0xb6f2e15289c623f2
D_RED=0xe161c44695560cb8

def dispatch_pair(disc, length, tail):
    ld = lddw(3, disc)
    je = I(0x1d, 2, 3); je['jump']=True  # jeq reg
    # if equal, check length then tail
    return ld, je

# We'll construct dispatch manually
ld_i = lddw(3, D_INIT)
je_i = I(0x1d, 2, 3); je_i['jump']=True
ld_d = lddw(3, D_DEP)
je_d = I(0x1d, 2, 3); je_d['jump']=True
ld_r = lddw(3, D_RED)
je_r = I(0x1d, 2, 3); je_r['jump']=True
ja_bad = I(0x05); ja_bad['jump']=True; ja_bad['target_obj']=swap

# length checks before tails
def len_check(expected, tail, fail):
    ld = I(0x79, 2, 1, 0x79d8)
    je = I(0x15, 2, 0, 0, expected); je['jump']=True; je['target_obj']=tail
    ja = I(0x05); ja['jump']=True; ja['target_obj']=fail
    return [ld, je, ja]

# fail target: swap start, which rejects count 3
fail = swap
chk_i = len_check(0x20, initial_tail[0], fail)
chk_d = len_check(0x18, deposit_tail[0], fail)
chk_r = len_check(0x10, redeem_tail[0], fail)

je_i['target_obj']=chk_i[0]
je_d['target_obj']=chk_d[0]
je_r['target_obj']=chk_r[0]

# length accept jumps to load discriminator
j20['target_obj']=load_disc
j18['target_obj']=load_disc
j10['target_obj']=load_disc

# layout failures currently jump to deposit 0xa10. Retarget those in layout_core to swap.
for it in layout_core:
    if it.get('jump') and off(it['target_obj'])==0xa10:
        it['target_obj']=swap

new = pre + layout_core + [j20, j18, j10, ja_swap, load_disc, store_disc] + new_checks + [load_saved, ld_i, je_i, ld_d, je_d, ld_r, je_r, ja_bad] + chk_i + chk_d + chk_r + initial_tail + deposit_tail + redeem_tail + rest

kept=set(id(x) for x in new)
# jumps whose target removed: deposit/redeem prefixes
for it in new:
    if it.get('jump'):
        tgt=it.get('target_obj')
        if tgt is None or id(tgt) not in kept:
            print('dangling', hex(off(it)), hex(it['c']), 'target', None if tgt is None else hex(off(tgt)))

slot=0
for it in new:
    it['slot']=slot
    slot += 2 if it['c']==0x18 else 1
for it in new:
    if it.get('jump'):
        it['target']=it['target_obj']['slot']
blob=encode(h,new)
open('lp-shared.so','wb').write(blob)
print('size', len(blob))
