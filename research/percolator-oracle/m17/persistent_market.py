"""M17: isolated fixture-only localnet persistence/restart experiment.

Requires the owner-pinned Agave executable and M12/M13 wrapper/probe.
No RPC URL argument, no external endpoint, no real keypair or funds.
"""
import argparse, base64, hashlib, json, pathlib, re, socket, struct, subprocess, tempfile, time, urllib.request
from solders.account import Account
from solders.compute_budget import request_heap_frame, set_compute_unit_limit
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.transaction import Transaction
from native.agave_replay import ready_blockhash, verify_image
from local_market import account_file, wait_for_rpc, rpc_account
from replay import check
from replay_market import MARKET, PORTFOLIO, MINT, FEED_ACCOUNT, RECEIVER, WRAPPER, ROOT as M13, setup_market, load_snapshot, profile


def local_rpc(port, method, *params):
    check(method in {'getGenesisHash','getVersion','getSignatureStatuses','sendTransaction','getAccountInfo'}, 'unexpected RPC method')
    request=urllib.request.Request(f'http://127.0.0.1:{port}', json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode(), {'Content-Type':'application/json'})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request,timeout=8) as response: reply=json.load(response)
    check('error' not in reply, f'{method}: {reply.get("error")}')
    return reply['result']


def digest(data): return hashlib.sha256(data).hexdigest()


def stop(child):
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=30)


def run(args):
    version=subprocess.check_output([args.validator,'--version'],text=True,timeout=10)
    check(re.match(r'solana-test-validator 4\.5\.2\s',version),'incorrect reference version')
    setup=setup_market(args.elf,args.probe)
    args.output.mkdir(parents=True,exist_ok=True)
    root=pathlib.Path(tempfile.mkdtemp(prefix='isolated-persistent-',dir=args.output)); port=args.rpc_port
    signer=Keypair()  # ephemeral test-only; never saved or printed
    identity=signer.pubkey()
    vm=setup['vm']; extra=[]
    for key in (MARKET,PORTFOLIO,MINT): extra+=account_file(root,key,vm.get_account(key))
    _,observed,price,_=load_snapshot(M13/'sol_receiver_update.json')
    publish=int(time.time())-2; data=bytearray(observed); struct.pack_into('<qq',data,93,publish,publish-1)
    extra+=account_file(root,FEED_ACCOUNT,Account(10**7,bytes(data),RECEIVER,False,0))
    command=[str(args.validator),'--ledger',str(root/'ledger'),'--bind-address','127.0.0.1','--rpc-port',str(port),'--faucet-port',str(port+2),'--dynamic-port-range','21000-21100','--mint',str(identity),'--bpf-program',str(WRAPPER),str(args.elf),*extra]
    def start(name,initial):
        log=root/name
        # Restart same ledger without --reset or genesis flags; do not create new fixtures.
        cmd=command if initial else [str(args.validator),'--ledger',str(root/'ledger'),'--bind-address','127.0.0.1','--rpc-port',str(port),'--faucet-port',str(port+2),'--dynamic-port-range','21000-21100']
        with log.open('w') as out: child=subprocess.Popen(cmd,cwd=root,stdout=out,stderr=subprocess.STDOUT)
        try: wait_for_rpc(child,port,log)
        except BaseException: stop(child); raise
        return child
    for candidate in (port,port+1,port+2,8000):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',candidate))
    child=start('initial.log',True)
    try:
        genesis=local_rpc(port,'getGenesisHash')
        # Verify RPC points to the fresh ledger created by this process.
        from solders.hash import Hash as GenesisHash
        check(str(GenesisHash.hash((root/'ledger'/'genesis.bin').read_bytes()))==genesis,'unexpected local genesis identity')
        check(local_rpc(port,'getVersion')['solana-core']=='4.5.2','wrong RPC version')
        deployment_slot=verify_image(port,WRAPPER,setup['elf'])
        slot,bh=ready_blockhash(port,max(deployment_slot,setup['profile']['last_good_slot']),timeout=25)
        account,before=rpc_account(port,MARKET)
        check(account['owner']==str(WRAPPER) and before==vm.get_account(MARKET).data,'unexpected initial market')
        for k in (PORTFOLIO,MINT):
            v,raw=rpc_account(port,k); expected=vm.get_account(k)
            check(v['owner']==str(expected.owner) and raw==expected.data,'unexpected genesis fixture')
        v,raw=rpc_account(port,FEED_ACCOUNT)
        check(v['owner']==str(RECEIVER) and raw==bytes(data),'unexpected receiver fixture')
        (root/'before-market.bin').write_bytes(before)
        metas=[AccountMeta(identity,True,True),AccountMeta(MARKET,False,True),AccountMeta(PORTFOLIO,False,True),AccountMeta(FEED_ACCOUNT,False,False)]
        ix=Instruction(WRAPPER,bytes.fromhex(setup['abi']['crank']),metas)
        msg=Message.new_with_blockhash([request_heap_frame(128*1024),set_compute_unit_limit(1_400_000),ix],identity,Hash.from_string(bh))
        tx=Transaction([signer],msg,Hash.from_string(bh))
        # This endpoint is hard-coded loopback, with an ephemeral genesis-funded test signer.
        sig=local_rpc(port,'sendTransaction',base64.b64encode(bytes(tx)).decode(),{'encoding':'base64','skipPreflight':False,'preflightCommitment':'finalized','minContextSlot':slot})
        check(sig==str(tx.signatures[0]),'signature mismatch')
        deadline=time.monotonic()+60
        while True:
            status=local_rpc(port,'getSignatureStatuses',[sig],{'searchTransactionHistory':True})['value'][0]
            if status:
                check(status['err'] is None,f'local transaction failed: {status}')
                if status.get('confirmationStatus')=='finalized': break
            check(time.monotonic()<deadline,'local finalization timed out'); time.sleep(.25)
        account,after=rpc_account(port,MARKET)
        check(account['owner']==str(WRAPPER) and before!=after,'state did not change')
        (root/'after-market.bin').write_bytes(after)
        decoded=json.loads(subprocess.check_output([args.probe,'profile',root/'after-market.bin']))
        check(decoded['last_good_slot']>=slot,'no freshness advance')
        profile(args.probe,Account(account['lamports'],after,WRAPPER,False,0),price,publish,decoded['last_good_slot'])
    finally: stop(child)
    child=start('restart.log',False)
    try:
        check(local_rpc(port,'getGenesisHash')==genesis,'restart genesis changed')
        verify_image(port,WRAPPER,setup['elf'])
        account,restarted=rpc_account(port,MARKET)
        check(account['owner']==str(WRAPPER) and restarted==after,'restart state mismatch')
        (root/'restart-market.bin').write_bytes(restarted)
        result={'status':'local_fixture_persistent_restart_verified','cluster':'localnet','genesis_hash':genesis,'wrapper_elf_sha256':setup['elf_sha256'],'transaction_signature':sig,'finalized_slot':status['slot'],'before_sha256':digest(before),'after_sha256':digest(after),'restart_sha256':digest(restarted),'profile':decoded,'fresh_authentication_verified':False,'public_network_used':False,'real_funds_used':False,'source':'timestamp-rebased local fixture only'}
        (root/'persistence.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
    finally: stop(child)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('validator','elf','probe','output'): p.add_argument('--'+name,type=pathlib.Path,required=True)
    p.add_argument('--rpc-port',type=int,default=19099)
    a=p.parse_args(); check(1024 <= a.rpc_port <= 65532,'invalid port')
    for name in ('validator','elf','probe','output'): setattr(a,name,getattr(a,name).expanduser().resolve())
    run(a)
