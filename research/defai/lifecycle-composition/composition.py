"""Fictional lifecycle observation and independent evidence binding.
No account lookup, wallet, funds, transaction, RPC or live staking.
"""
import hashlib, json

PINS = {
  "lifecycle_head": "a3f49902ec4d484ec20dc905611ddfefa6d908a3",
  "adapter_head": "5c317bd73aee93c2386b51d76125f776d1e602ea",
  "lifecycle_fixture_sha256": "e82d222ee0a760611f3a911c9a96318730c88649ba6c041c3453b915ef41aa98",
  "adapter_fixture_sha256": "ce025103e206648f545e02d1f213ec2c6a94d1a1370d5e80c80c8b669bb5901f",
  "reported_proof_sha256": "c85086fa6e048f96127bd607264c240ac409d5544a07e2895180e36b92449af0",
  "reported_elf_sha256": "9392857bac6d575a5825a539890ac196138673a84bc645c41324178733b8d3b4",
}

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()

def report():
    # Original classroom bookkeeping fixture; the labels correspond to
    # lifecycle phases only, not native Solana Stake account semantics.
    rows = [
      ("initialized", 100, 0, 0, 0, 0),
      ("activating", 0, 100, 0, 0, 0),
      ("active", 0, 0, 100, 0, 0),
      ("deactivating", 0, 0, 0, 100, 0),
      ("deactivated", 0, 0, 0, 0, 100),
    ]
    views=[]
    for i,(label,inactive,warmup,active,cooling,retired) in enumerate(rows):
        assert sum((inactive,warmup,active,cooling,retired))==100
        views.append({"step":i,"fictional_phase":label,"synthetic_units":100,
                      "inactive":inactive,"warmup":warmup,"active":active,
                      "cooling":cooling,"retired":retired,"network":None})
    evidence={"schema":"crust-fixture-composition/v1","scope":"fictional classroom units only",
              "source_pins":PINS, "proof_status":"reported_not_reproved",
              "adapter_status":"source_reference_only", "native_stake_equivalence":False,
              "custody_status":"not_implemented", "deployment_status":"not_ready",
              "views":views}
    return {"evidence":evidence,"report_sha256":hashlib.sha256(canonical(evidence)).hexdigest()}

if __name__=="__main__":
    print(json.dumps(report(), sort_keys=True,indent=2))

def verify_supplied_sources(lifecycle_fixture, adapter_fixture, proof_receipt):
    """Checks identity of supplied bytes, never infers proof validity."""
    inputs = {"lifecycle_fixture_sha256": lifecycle_fixture,
              "adapter_fixture_sha256": adapter_fixture,
              "reported_proof_sha256": proof_receipt}
    return {key: hashlib.sha256(value).hexdigest() == PINS[key]
            for key, value in inputs.items()}
