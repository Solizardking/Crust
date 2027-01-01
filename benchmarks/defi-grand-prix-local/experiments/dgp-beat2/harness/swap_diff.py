import sys, struct, json
sys.path.insert(0, '.')
from common import *
from run_grand_prix import Codec, elf_path, pk

A = sys.argv[1]; B = sys.argv[2]
c = Codec('crust', 'lp')

def setup(path):
    pid = c.pid
    vm = new_vm({pid: open(path,'rb').read()})
    pool = pk(31); pos = pk(32); pos2 = pk(33); auth = pk(34); bob = pk(35)
    for k in (auth, bob):
        put(vm, k, 10**9, b'', SYSTEM)
    put(vm, pool, 10**9, bytes(c.size('pool')), pid)
    put(vm, pos, 10**9, bytes(c.size('pos')), pid)
    put(vm, pos2, 10**9, bytes(c.size('pos')), pid)
    w=[pool,pos,pos2]
    send(vm, pid, [(pool, True, True), (auth, True, False)], c.data('create_pool', struct.pack('<2Q', 30, 5)), w)
    for p,h in ((pos,auth),(pos2,bob)):
        send(vm, pid, [(p, True, True), (pool, False, False), (h, True, False)], c.data('open_position'), w)
    send(vm, pid, [(pool, False, True), (pos, False, True), (auth, True, False)], c.data('initial_deposit', struct.pack('<3Q', 1_000_000, 4_000_000, 2_000_000)), w)
    return vm, pool, w

SA = c.tags['swap_a_to_b']; SB = c.tags['swap_b_to_a']
cases = []
for name, tag in (('a2b', SA), ('b2a', SB)):
    for amt, mn in ((1000, 0), (50000, 0), (1, 0), (0, 0), (1000, 10**9), (2**32, 0), (2**40, 0), (123456, 5), (999999, 0), (3_000_000, 0)):
        cases.append((f'{name} in={amt} min={mn}', tag + struct.pack('<2Q', amt, mn), [(True)]))
    cases.append((f'{name} short data', tag + struct.pack('<Q', 1000), [(True)]))
    cases.append((f'{name} long data', tag + struct.pack('<3Q', 1000, 0, 0), [(True)]))
cases.append(('unknown discriminator', bytes(8) + struct.pack('<2Q', 1000, 0), [(True)]))
cases.append(('readonly pool a2b', SA + struct.pack('<2Q', 1000, 0), [(False)]))

# sequences: run each case from fresh funded state, and also chained
res=[]
mismatch=0
for label, data, flags in cases:
    outs=[]
    for path in (A,B):
        vm,pool,w=setup(path)
        r=send(vm, c.pid, [(pool, False, flags[0])], data, w)
        outs.append((r['ok'], r['code'], r['cu'], r['after'][0][0].hex()))
    same = outs[0][:2]==outs[1][:2] and outs[0][3]==outs[1][3]
    if not same: mismatch+=1
    print(('OK ' if same else 'DIFF'), label, 'A', outs[0][:3], 'B', outs[1][:3], '' if outs[0][3]==outs[1][3] else 'STATE DIFF')

# chained swaps both directions, plus refusals in between
seq=[]
for i in range(12):
    seq.append((SA if i%3 else SB) + struct.pack('<2Q', 1000*(i+1), 0))
seq.append(SB + struct.pack('<2Q', 10, 10**12))
seq.append(SA + struct.pack('<2Q', 777, 0))
seq.append(SB + struct.pack('<2Q', 0, 0))
seq.append(SA + struct.pack('<2Q', 4242, 1))
vms=[setup(p) for p in (A,B)]
for j,data in enumerate(seq):
    outs=[]
    for vm,pool,w in vms:
        r=send(vm, c.pid, [(pool, False, True)], data, w)
        outs.append((r['ok'], r['code'], r['cu'], r['after'][0][0].hex()))
    same = outs[0][:2]==outs[1][:2] and outs[0][3]==outs[1][3]
    if not same: mismatch+=1
    print(('OK ' if same else 'DIFF'), 'chain', j, data[:8].hex(), 'A', outs[0][:3], 'B', outs[1][:3], '' if outs[0][3]==outs[1][3] else 'STATE DIFF')

# unfunded pool swaps
for tag,nm in ((SA,'a2b'),(SB,'b2a')):
    outs=[]
    for path in (A,B):
        pid=c.pid
        vm=new_vm({pid: open(path,'rb').read()})
        pool=pk(31); auth=pk(34)
        put(vm, auth, 10**9, b'', SYSTEM)
        put(vm, pool, 10**9, bytes(c.size('pool')), pid)
        send(vm, pid, [(pool, True, True), (auth, True, False)], c.data('create_pool', struct.pack('<2Q', 30, 5)), [pool])
        r=send(vm, pid, [(pool, False, True)], tag+struct.pack('<2Q', 1000, 0), [pool])
        outs.append((r['ok'], r['code'], r['cu'], r['after'][0][0].hex()))
    same = outs[0][:2]==outs[1][:2] and outs[0][3]==outs[1][3]
    if not same: mismatch+=1
    print(('OK ' if same else 'DIFF'), 'unfunded', nm, 'A', outs[0][:3], 'B', outs[1][:3])
print('mismatches', mismatch)
