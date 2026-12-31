"""Local nonfinancial provenance check for a fictional lab instrument.
No external price feed, market, wallet or Solana integration.
"""
import hashlib,json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat

# Deterministic, public test fixture. Never reuse for any actual identity.
test_key=Ed25519PrivateKey.from_private_bytes(bytes(range(32)))
public=test_key.public_key()
def fixture(n):
    return json.dumps({"domain":"fictional-lab-reading/v1","instrument":"fictional-device-A","reading":100+n,"sequence":n},sort_keys=True,separators=(",",":")).encode()
rows=[]
for n in range(32):
    message=fixture(n)
    signature=test_key.sign(message)
    public.verify(signature,message)
    rows.append({"message_sha256":hashlib.sha256(message).hexdigest(),"signature_sha256":hashlib.sha256(signature).hexdigest()})
print(json.dumps({"schema":"crust/fictional-provenance-canary/v1","provider":"cryptography Ed25519","fixture_public_key_sha256":hashlib.sha256(public.public_bytes(Encoding.Raw,PublicFormat.Raw)).hexdigest(),"ordinary_verified_observations":len(rows),"receipt_sha256":hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"onchain_authentication":False,"provider_authenticated":False,"real_price_data":False,"market_integration":False},sort_keys=True,indent=2))
