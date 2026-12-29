"""Fixed canonical Anton ELF certificate request, never a kernel verdict.

Only the original canonical source and ELF from the independently replayed
Anton example are admitted. No compiler import or source normalization.
The generated Lean theorem checks all supplied bytes against the separately
written instruction-table model. Hash matches alone are not proofs.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

SOURCE_SHA256 = "56d33dc538a664fe6089ef60fb5d8fb067cada24c980c0d066c8ae6a0bc94bb0"
ELF_SHA256 = "60d801d42861d411efcea01271786a8a6ec5a2961f443ebe66532edea31e62fb"
ELF_BYTES = 384


def digest(data):
    return sha256(data).hexdigest()


def certificate_request(source, image):
    if type(source) is not bytes or len(source) > 8192 or digest(source) != SOURCE_SHA256:
        raise ValueError("Expected pinned canonical Anton source")
    if type(image) is not bytes or len(image) != ELF_BYTES or digest(image) != ELF_SHA256:
        raise ValueError("Expected pinned 384-byte Anton ELF")
    rows = [", ".join(str(x) for x in image[i:i+16]) for i in range(0, len(image), 16)]
    byte_list = ",\n  ".join(rows)
    lean = f"""import AntonByteModel

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

namespace Crust.ConcreteAnton
open Crust.AntonByteModel

def artifactBytes : List Nat := [
  {byte_list}
]

theorem byte_count : artifactBytes.length = 384 := by decide
theorem exact_bytes : artifactBytes = canonicalElf := by decide

theorem artifact_accepts_iff (mem : Mem)
    (b a n e v c b' v' c' n' : Nat)
    (h0 : mem 0 = 0) (h8 : mem 8 = 80)
    (hb : mem 16 = b) (ha : mem 24 = a) (hn : mem 32 = n)
    (he : mem 40 = e) (hv : mem 48 = v) (hc : mem 56 = c)
    (hb' : mem 64 = b') (hv' : mem 72 = v') (hc' : mem 80 = c')
    (hn' : mem 88 = n') :
    runImage artifactBytes mem = some 0 ↔ Crust.AntonTrade.accepts b a n e v c b' v' c' n' := by
  unfold runImage
  rw [if_pos exact_bytes]
  exact execute_accepts_iff mem b a n e v c b' v' c' n'
    h0 h8 hb ha hn he hv hc hb' hv' hc' hn'

#print axioms exact_bytes
#print axioms artifact_accepts_iff
end Crust.ConcreteAnton
"""
    return lean, {"schema": "crust/anton-byte-request/v1",
                  "source_sha256": SOURCE_SHA256, "elf_sha256": ELF_SHA256,
                  "elf_bytes": ELF_BYTES, "instructions": 33,
                  "lean_source_sha256": digest(lean.encode("utf-8")),
                  "status": "exact_hash_recognized_kernel_not_run",
                  "kernel_checked": False, "runtime_replayed": False,
                  "deployed": False, "vault_implemented": False}


def read_bounded(path, limit):
    with path.open("rb") as f:
        return f.read(limit+1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--elf", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    try:
        lean, request = certificate_request(read_bounded(a.source, 8192),
                                            read_bounded(a.elf, ELF_BYTES))
        a.out.mkdir()
        for name, data in (("ConcreteAnton.lean", lean),
                           ("byte-request.json", json.dumps(request, indent=2, sort_keys=True)+"\n")):
            with (a.out/name).open("x", encoding="utf-8", newline="\n") as f:
                f.write(data)
        print(json.dumps(request, sort_keys=True))
    except (OSError, ValueError) as exc:
        p.exit(1, f"Anton certificate rejected: {exc}\n")


if __name__ == "__main__":
    main()
