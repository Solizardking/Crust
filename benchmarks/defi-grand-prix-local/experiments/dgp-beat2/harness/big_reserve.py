import sys, struct
sys.path.insert(0,'.')
from common import *
from run_grand_prix import Codec, pk
c=Codec('crust','lp')
path=sys.argv[1]
pid=c.pid

def run(reserve):
    vm=new_vm({pid: open(path,'rb').read()})
    pool=pk(31); pos=pk(32); auth=pk(34)
    put(vm, auth, 10**9, b'', SYSTEM)
    # pool data: tag 8, authority 32, reserve_a, reserve_b, lp_supply, bucket_a, bucket_b, fee, protocol
    tag=bytes.fromhex('f19a6d0411b16dbc')
    data=tag + bytes(auth) + struct.pack('<7Q', reserve, reserve, reserve, 0, 0, 30, 5)
    put(vm, pool, 10**9, data, pid)
    posdata=bytes.fromhex('aabc8fe47a40f7d0') + bytes(pool) + bytes(auth) + struct.pack('<Q', 0)
    put(vm, pos, 10**9, posdata, pid)
    w=[pool,pos]
    r=send(vm, pid, [(pool, False, True), (pos, False, True), (auth, True, False)], c.data('deposit', struct.pack('<2Q', 1000, 10**18)), w)
    print('reserve', reserve, 'deposit', r['ok'], r['code'], r['cu'])
    r=send(vm, pid, [(pool, False, True), (pos, False, True), (auth, True, False)], c.data('redeem', struct.pack('<Q', 1)), w)
    print('reserve', reserve, 'redeem', r['ok'], r['code'], r['cu'])
    r=send(vm, pid, [(pool, False, True)], c.tags['swap_a_to_b']+struct.pack('<2Q', 1000, 0), [pool])
    print('reserve', reserve, 'swap', r['ok'], r['code'], r['cu'])
for x in (10**6, 2**32-1, 2**32, 2**40, 2**63, 2**64-1):
    run(x)
