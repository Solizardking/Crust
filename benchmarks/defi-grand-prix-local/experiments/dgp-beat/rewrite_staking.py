import copy
from sbpf import decode, encode

def clone(it):
    return copy.deepcopy(it)

def lddw(reg, value):
    low = value & 0xffffffff
    high = (value >> 32) & 0xffffffff
    if low >= 1<<31: low -= 1<<32
    if high >= 1<<31: high -= 1<<32
    return {'c':0x18,'d':reg,'s':0,'o':0,'i':low,'hi':high,'wide':True,'target':None,'jump':False,'slot':None,'id':None}

def jmp_ins(c, d, s, imm, target):
    return {'c':c,'d':d,'s':s,'o':0,'i':imm,'wide':False,'target':target,'jump':True,'slot':None,'id':None}

def plain(c,d,s,o,i):
    return {'c':c,'d':d,'s':s,'o':o,'i':i,'wide':False,'target':None,'jump':False,'slot':None,'id':None}

def build():
    header, ins = decode('/tmp/dgp-opt/staking/staking.so')
    byslot = {it['slot']: it for it in ins}
    def take(a, b):
        # inclusive slots a..b, but lddw occupies two slots so include if slot in range
        out=[]
        for it in ins:
            if a <= it['slot'] <= b:
                c=clone(it)
                c['id']=it['slot']
                out.append(c)
        return out

    NOMATCH = 327
    OPEN_TAG = 0x2d3cbdc7479bdce4
    STAKE_TAG = 0x6cb3d1c812cab0ce
    UNSTAKE_TAG = 0xe1327ccd2a6b5f5a
    CLAIM_TAG = 0xd26c9fd5c1d6c63e

    # labels as negative ids
    L_OPEN = -1
    L_SHARED = -2
    L_UNCHECK = -3
    L_MUL = -4
    L_STAKE = -5
    L_UNSTAKE = -6
    L_CLAIM = -7
    L_NOMATCH = -8

    out=[]
    # layout prefix slots 0..12, redirect next-instruction targets to nomatch
    prefix = take(0, 12)
    nexts = {64, 147, 233, 327}
    for it in prefix:
        if it.get('jump') and it['target'] in nexts:
            it['target'] = L_NOMATCH
    out += prefix

    # save discriminator r2 to [r10-48]
    out.append(plain(0x7b, 10, 2, -48, 0))

    def cmp_eq(tag, target):
        return [lddw(3, tag), jmp_ins(0x1d, 2, 3, 0, target)]

    out += cmp_eq(OPEN_TAG, L_OPEN)
    out += cmp_eq(STAKE_TAG, L_SHARED)
    out += cmp_eq(UNSTAKE_TAG, L_SHARED)
    out += cmp_eq(CLAIM_TAG, L_SHARED)
    out.append(jmp_ins(0x05, 0, 0, 0, L_NOMATCH))

    # open body slots 16..61, label at first
    open_body = take(16, 63)
    open_body[0]['label'] = L_OPEN
    out += open_body

    shared = take(80, 116)
    shared[0]['label'] = L_SHARED
    out += shared

    # if discriminator == unstake, do amount <= staked
    out.append(plain(0x79, 2, 10, -48, 0))  # ldxdw r2, [r10-48]
    out += [lddw(3, UNSTAKE_TAG), jmp_ins(0x1d, 2, 3, 0, L_UNCHECK)]
    out.append(jmp_ins(0x05, 0, 0, 0, L_MUL))
    uncheck = take(200, 202)
    uncheck[0]['label'] = L_UNCHECK
    out += uncheck
    out.append(jmp_ins(0x05, 0, 0, 0, L_MUL))

    mul = take(117, 130)
    mul[0]['label'] = L_MUL
    # keep rewards across the shared muldiv; claim reads them afterwards
    save = plain(0x79, 2, 1, 144, 0)  # ldxdw r2, [r1+144] rewards
    save2 = plain(0x7b, 10, 2, -56, 0)
    save['label'] = L_MUL
    del mul[0]['label']
    out += [save, save2] + mul

    # dispatch tails
    out.append(plain(0x79, 2, 10, -48, 0))
    out += cmp_eq(STAKE_TAG, L_STAKE)
    out += cmp_eq(UNSTAKE_TAG, L_UNSTAKE)
    out += cmp_eq(CLAIM_TAG, L_CLAIM)
    out.append(jmp_ins(0x05, 0, 0, 0, L_NOMATCH))

    stake_tail = take(131, 146)
    stake_tail[0]['label'] = L_STAKE
    out += stake_tail
    unstake_tail = take(217, 232)
    unstake_tail[0]['label'] = L_UNSTAKE
    out += unstake_tail
    claim_tail = take(302, 326)
    claim_tail[0]['label'] = L_CLAIM
    # original claim loaded saved rewards from [r10-32]; shared path stores them at [r10-56]
    if claim_tail[0]['c'] == 0x79 and claim_tail[0]['o'] == -32:
        claim_tail[0]['o'] = -56
    else:
        raise SystemExit('claim tail start unexpected')
    out += claim_tail

    # errors and helper from slot 327 to end
    rest = take(327, 10000)
    rest[0]['label'] = L_NOMATCH
    out += rest

    # map original slot -> new? targets are original slots or labels.
    # original instructions keep target as original slot.
    # labels are negative and attached to instructions.
    labels = {}
    for it in out:
        if 'label' in it:
            labels[it['label']] = it
    orig_to_new = {}
    for it in out:
        if it.get('id') is not None:
            orig_to_new[it['id']] = it

    for it in out:
        if not it.get('jump'):
            continue
        t = it['target']
        if t in labels:
            it['target_obj'] = labels[t]
        elif t in orig_to_new:
            it['target_obj'] = orig_to_new[t]
        else:
            raise SystemExit(f'unresolved target {t} at id {it.get("id")}')

    # assign slots
    slot=0
    for it in out:
        it['slot']=slot
        slot += 2 if it['c']==0x18 else 1
    for it in out:
        if it.get('jump'):
            it['target'] = it['target_obj']['slot']
    blob = encode(header, out)
    open('/tmp/dgp-beat/staking.so','wb').write(blob)
    print('staking bytes', len(blob), 'ins', len(out))

if __name__ == '__main__':
    build()
