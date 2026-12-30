import hashlib,json
from pathlib import Path
from verify.program import prove_program
import z3
root=Path("research/percolator-oracle")
s=(root/"m1/observation_report.crust").read_text()
assert s.endswith((root/"observation.crust").read_text())
r=prove_program(s)
assert r["status"]=="proved" and r["bytes"]["status"]=="proved"
assert len(r["rules"])==10 and all(x["status"]=="proved" for x in r["rules"])
out={"schema":"crust/percolator-oracle-observation-m1/v1","compiler_base":"51cc5d198bd567d684ab4f23488f94421ef79a0d","compiler_tree":"4467c37ea2eedf34245cd89f1fc4f0cf65f2201b","verify_tree":"31115ff4e04bb1af6029fb68536be0600a21b3b6","z3_version":z3.get_version_string(),"m0_source_sha256":hashlib.sha256((root/"observation.crust").read_bytes()).hexdigest(),"source_sha256":r["source_sha256"],"elf_bytes":r["elf_bytes"],"elf_sha256":r["elf_sha256"],"compiled_byte_check":r["bytes"]["status"],"rules":[{"rule":x["rule"],"status":x["status"]} for x in r["rules"]],"live_data":False,"agave_execution":False,"percolator_parity":False,"price_oracle":False,"voting":False,"scope":"fictional integer observation summaries only; no live prices, authentication, market or settlement logic"}
print(json.dumps(out,sort_keys=True,indent=2))
