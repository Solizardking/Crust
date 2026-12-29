"""CTC1 transfer exact-ELF certificate request, never a kernel verdict.

Admits only the pinned CTC1 source and 880-byte image recorded in
benchmarks/ctc1-pinocchio/workload-v1.json. No compiler import. The generated
Lean file checks every supplied byte against the instruction-table encoding in
Ctc1ByteModel.lean and restates the refinement theorem for those bytes.
A hash match alone is not a proof.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

SOURCE_SHA256 = "46721bdd932db6a4650bfb8b6818a59cb1f18da4a832abda62fcf2b9e4d830aa"
ELF_SHA256 = "3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793"
ELF_BYTES = 880


def digest(data):
    return sha256(data).hexdigest()


def certificate_request(source, image):
    if type(source) is not bytes or len(source) > 8192 or digest(source) != SOURCE_SHA256:
        raise ValueError("Expected pinned CTC1 source stdlib/token.crust")
    if type(image) is not bytes or len(image) != ELF_BYTES or digest(image) != ELF_SHA256:
        raise ValueError("Expected pinned 880-byte CTC1 ELF")
    rows = [", ".join(str(x) for x in image[i:i+16]) for i in range(0, len(image), 16)]
    byte_list = ",\n  ".join(rows)
    lean = f"""import Ctc1Refine

set_option maxRecDepth 16384

namespace Crust.ConcreteCtc1
open Crust.Ctc1ByteModel Crust.Ctc1Refine

def artifactBytes : List Nat := [
  {byte_list}
]

theorem byte_count : artifactBytes.length = 880 := by decide
theorem exact_bytes : artifactBytes = canonicalElf := by decide

open Classical in
theorem artifact_spec (m8 m64 : Mem) (hw : WordMem m64) :
    runImage artifactBytes m8 m64 =
      if accepts m8 m64 then some (0, specWrites m64) else some (1, []) := by
  unfold runImage
  rw [if_pos exact_bytes]
  exact execute_spec m8 m64 hw

#print axioms exact_bytes
#print axioms artifact_spec
end Crust.ConcreteCtc1
"""
    return lean, {"schema": "crust/ctc1-byte-request/v1",
                  "source_sha256": SOURCE_SHA256, "elf_sha256": ELF_SHA256,
                  "elf_bytes": ELF_BYTES, "instructions": 95,
                  "lean_source_sha256": digest(lean.encode("utf-8")),
                  "status": "exact_hash_recognized_kernel_not_run",
                  "kernel_checked": False, "runtime_replayed": False, "deployed": False}


def read_bounded(path, limit):
    with path.open("rb") as f:
        return f.read(limit + 1)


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
        for name, data in (("ConcreteCtc1.lean", lean),
                           ("byte-request.json", json.dumps(request, indent=2, sort_keys=True) + "\n")):
            with (a.out / name).open("x", encoding="utf-8", newline="\n") as f:
                f.write(data)
        print(json.dumps(request, sort_keys=True))
    except (OSError, ValueError) as exc:
        p.exit(1, f"CTC1 certificate rejected: {exc}\n")


if __name__ == "__main__":
    main()
