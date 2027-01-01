import struct

JUMPS = {0x05, 0x15, 0x1d, 0x25, 0x2d, 0x35, 0x3d, 0x45, 0x4d, 0x55, 0x5d, 0xa5, 0xad, 0xb5, 0xbd, 0xc5, 0xcd, 0xd5, 0xdd}

def decode(path):
    b = open(path, 'rb').read()
    assert b[:4] == b'\x7fELF'
    text = b[120:]
    ins = []
    i = 0
    slot = 0
    while i < len(text):
        c, ds, off, imm = struct.unpack_from('<BBhi', text, i)
        d, s = ds & 0xf, ds >> 4
        wide = c == 0x18
        item = {'c': c, 'd': d, 's': s, 'o': off, 'i': imm, 'slot': slot, 'wide': wide, 'target': None}
        if wide:
            imm2 = struct.unpack_from('<i', text, i+12)[0]
            item['hi'] = imm2
            i += 16
            slot += 2
        else:
            i += 8
            slot += 1
        ins.append(item)
    # resolve jumps
    slots = {}
    for idx, it in enumerate(ins):
        slots[it['slot']] = idx
    for idx, it in enumerate(ins):
        if it['c'] in JUMPS or (it['c'] == 0x85 and it['s'] == 1) or (it['c'] == 0x05):
            width = 2 if it['wide'] else 1
            rel = it['i'] if it['c'] == 0x85 else it['o']
            tgt = it['slot'] + width + rel
            it['target'] = tgt
            it['jump'] = True
        else:
            it['jump'] = False
    return b[:120], ins

def encode(header, ins):
    # assign slots
    slot = 0
    for it in ins:
        it['slot'] = slot
        slot += 2 if it['c'] == 0x18 else 1
    out = bytearray()
    for it in ins:
        off = it['o']
        if it.get('jump') and it.get('target') is not None:
            width = 2 if it['c'] == 0x18 else 1
            off = it['target'] - it['slot'] - width
            if it['c'] == 0x85:
                it = dict(it)
                it['i'] = off
                off = it['o']
            elif not -32768 <= off <= 32767:
                raise SystemExit(f'jump out of range {off}')
        ds = (it['d'] & 0xf) | ((it['s'] & 0xf) << 4)
        out += struct.pack('<BBhi', it['c'], ds, off, it['i'])
        if it['c'] == 0x18:
            out += struct.pack('<BBhi', 0, 0, 0, it.get('hi', 0))
    code = bytes(out)
    h = bytearray(header)
    struct.pack_into('<Q', h, 64+32, len(code))  # p_filesz
    struct.pack_into('<Q', h, 64+40, len(code))  # p_memsz
    return bytes(h) + code

def show(ins):
    for it in ins:
        extra = f" -> {it['target']}" if it.get('jump') else ''
        hi = f" hi={it.get('hi')}" if it['c']==0x18 else ''
        print(it['slot'], hex(it['c']), it['d'], it['s'], it['o'], it['i'], hi, extra)
