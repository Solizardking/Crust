"""Scoped exact-ELF suffix proof for the pinned historical capture, not the adapter.

Only the instructions after the one Clock syscall are modeled. Prior parser
and metadata checks and syscall semantics remain assumptions. Clock result
and signed timestamp are arbitrary 64-bit values; account slots are the
captured values. This verifies acceptance equivalence, not error numbers.
"""
import hashlib,json
from pathlib import Path
import z3
from build_gate import compile_gate, GET_CLOCK
from verify.abi import elf_text
from verify.sbpf import Engine, State,STACK, bv
root=Path(__file__).resolve().parent
m18=json.loads((root.parent/"m18"/"receipt.json").read_text())
image=compile_gate()
text,_,entry=elf_text(image)
eng=Engine(text,timeout_ms=60000)
assert entry==0
calls=[i for i,(op,regs,off,imm) in enumerate(eng.code) if op==0x85]
assert len(calls)==1 and eng.code[calls[0]][3]&0xffffffff==GET_CLOCK
i=calls[0]
# Verify the exact instruction that points r1 at Clock's 40-byte stack.
assert eng.code[i-2]==(0xbf,0xa1,0,0)
op,regs,off,offset=eng.code[i-1]
assert (op,regs,off)==(0x07,0x01,0) and offset==-88
result,time=z3.BitVecs("clock_result clock_unix_timestamp",64)
mem={STACK-8:1,STACK-16:1,STACK-32:m18["publish_time"],STACK-40:m18["price_mantissa"],STACK-48:m18["confidence_mantissa"],STACK+offset+32:time}
# Verify captured constants satisfy the independent policy's numeric bounds.
p,c=m18["price_mantissa"],m18["confidence_mantissa"]
assert 100<=p<=10**12 and c<=10**12 and c*10000<=p*50
want=z3.And(result==0,time>=m18["publish_time"],time<=m18["publish_time"]+30)
state=State(mem,pc=i+1);state.reg[0]=result
counts={"paths":0,"queries_unsat":0}
def check(kind,s):
    assert kind=="exit",kind
    counts["paths"]+=1
    eng.solver.push();eng.solver.add((bv(s.reg[0])==0)!=want)
    assert eng.solver.check()==z3.unsat
    eng.solver.pop();counts["queries_unsat"]+=1
eng.run(state,check)
print(json.dumps({"schema":"crust/m21-clock-suffix-proof/v1","elf_sha256":hashlib.sha256(image).hexdigest(),"start_pc":i+1,"z3":z3.get_version_string(),"fixed_capture":m18["data_sha256"],"clock_result_and_timestamp_symbolic":True,"status":"proved",**counts,"full_adapter_proof":False,"syscall_semantics_proved":False,"provider_authenticated":False},indent=2))
