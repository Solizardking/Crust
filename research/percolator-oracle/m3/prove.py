import json
from pathlib import Path
from verify.program import prove_program
import z3
root=Path(__file__).resolve().parent
source=(root/"bounded_sample_record.crust").read_text()
r=prove_program(source)
assert r["status"]=="proved" and r["bytes"]["status"]=="proved"
assert all(i["status"]=="proved" for i in r["rules"])
print(json.dumps({"schema":"crust/fictional-bounded-sample-record/v1","source_sha256":r["source_sha256"],"elf_sha256":r["elf_sha256"],"elf_bytes":r["elf_bytes"],"compiler_base":"51cc5d198bd567d684ab4f23488f94421ef79a0d","compiler_tree":"4467c37ea2eedf34245cd89f1fc4f0cf65f2201b","verify_tree":"31115ff4e04bb1af6029fb68536be0600a21b3b6","z3_version":z3.get_version_string(),"compiled_byte_check":r["bytes"]["status"],"rules":[{"rule":x["rule"],"status":x["status"]} for x in r["rules"]],"scope":"fictional local reading record; label is not authenticated source identity","source_authentication":False,"agave_execution":False,"percolator_parity":False,"voting":False,"live_data":False,"market_integration":False},indent=2,sort_keys=True))
