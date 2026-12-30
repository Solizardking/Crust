"""Read-only verifier for the exact owner-supplied local M14 archive; no extraction."""
import hashlib, io, json, pathlib, sys, tarfile
SHA = lambda data: hashlib.sha256(data).hexdigest()
OUTER='1de1b07e55a7178b7916267baaf138efe289a82553ff1cac4364e477147d3f71'
EXPECTED={
 'market.json':'f1ed14b0586b103e671a500a96edda2618cbcf13d7a15f24f822be80437f8798',
 'simulated-market.bin':'f7fe312b2bb5e2f7cb6773d42c01650d1c707ea4765c77add705b9099b66d1ec',
 'ledger/genesis.tar.bz2':'1f1225884b3a5c47cb27fe85a795d2d150939a10539a55677c8bbcd0693f170c',
}
ELF='6afacadef4b755f04fa209030b0874c3e9dd9cdf77a611c7f07ef641e613df9d'
GENESIS='683d6149fe1c95fea5c5a4848e17f2002bdf2a981548a524eef98fee9ac671fd'
def require(ok, message):
 if not ok: raise ValueError(message)
def read_member(archive,name,limit):
 members=[m for m in archive.getmembers() if m.name==name]
 require(len(members)==1 and members[0].isfile() and members[0].size<=limit,'unexpected member '+name)
 return archive.extractfile(members[0]).read()
def b58(raw):
 alphabet='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'; n=int.from_bytes(raw,'big'); s=''
 while n: n,r=divmod(n,58); s=alphabet[r]+s
 return '1'*(len(raw)-len(raw.lstrip(b'\0')))+s
def main(path):
 raw=path.read_bytes(); require(SHA(raw)==OUTER,'outer hash mismatch')
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as outer:
  require(set(outer.getnames())==set(EXPECTED)|{'artifact-sha256.txt','reference-identity.txt'} and len(outer.getmembers())==5,'unexpected archive members')
  artifacts={n:read_member(outer,n,1_000_000) for n in EXPECTED}
 for n,data in artifacts.items(): require(SHA(data)==EXPECTED[n],'hash mismatch '+n)
 receipt=json.loads(artifacts['market.json']); require(receipt['status']=='agave_rpc_verified' and receipt['cluster']=='localnet' and receipt['simulated_update_persisted'] is False,'receipt scope mismatch')
 require(artifacts['market.json']==pathlib.Path(__file__).with_name('market.json').read_bytes(),'published receipt mismatch')
 with tarfile.open(fileobj=io.BytesIO(artifacts['ledger/genesis.tar.bz2']),mode='r:bz2') as inner: genesis=read_member(inner,'genesis.bin',4_000_000)
 require(SHA(genesis)==GENESIS and b58(hashlib.sha256(genesis).digest())==receipt['genesis_hash'],'genesis hash mismatch')
 require(len(genesis)==2934304,'genesis size mismatch'); require(SHA(genesis[1476414:1476414+1456680])==ELF==receipt['wrapper_elf_sha256'],'embedded ELF mismatch')
 require(len(artifacts['simulated-market.bin'])==3082,'post-state size mismatch')
 print(json.dumps({'archive_hash':'matched','artifact_hashes':3,'genesis_hash':receipt['genesis_hash'],'embedded_elf_sha256':ELF,'post_state_bytes':3082,'execution_replayed':False},indent=2))
if __name__=='__main__': main(pathlib.Path(sys.argv[1]))
