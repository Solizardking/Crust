"""Read-only fictional runtime boundary canary. No live provider or transaction."""
from pathlib import Path
from compiler.spec import check_spec,parse_spec_source
from compiler.sbpf_finance_wide import elf
from compiler.sbpf_x402_release import (Kernel,align8,MAX_PERMITTED_DATA_INCREASE,KEY,OWNER,LEN,DATA,
    MOV,MOVI,ADDI,LDX,LDXB,STX,CALL,GET_CLOCK,JNEI,JNE,EXIT)

# These are deliberately fictional fixed fixture keys, not a public provider ID.
FIXTURE_ACCOUNT=bytes([41])*32
FIXTURE_OWNER=bytes([42])*32
FEED_TAG=b"labfeed1"
SIZE=32
JSLTI=0xc5
ROOT=Path(__file__).parent

def compile_gate():
    functions={f.name:f for f in check_spec(parse_spec_source((ROOT/"runtime_gate.crust").read_text())).helpers}
    a=Kernel(functions)
    op,jmp=a.op,a.jmp
    params=("sourceMatches","feedMatches","now","observed","price","confidence")
    env={n:a.alloc(8) for n in params}
    op(MOV,9,1)
    op(LDX,2,9,0);jmp(JNEI,2,0,"bad",1)
    # One unique, fixed-size account; no caller instruction data.
    op(LDXB,2,9,8);jmp(JNEI,2,0,"bad",255)
    op(LDX,2,9,8+LEN);jmp(JNEI,2,0,"bad",SIZE)
    tail=8+DATA+align8(SIZE)+MAX_PERMITTED_DATA_INCREASE+8
    op(LDX,2,9,tail);jmp(JNEI,2,0,"bad",0)
    for loc,raw in ((8+KEY,FIXTURE_ACCOUNT),(8+OWNER,FIXTURE_OWNER),(8+DATA,FEED_TAG)):
        for i in range(0,len(raw),8):
            op(LDX,2,9,loc+i);a.const(3,int.from_bytes(raw[i:i+8],"little"));jmp(JNE,2,3,"bad")
    for n in ("sourceMatches","feedMatches"):
        op(MOVI,2,i=1);op(STX,10,2,env[n])
    for n,off in (("observed",8),("price",16),("confidence",24)):
        op(LDX,2,9,8+DATA+off);op(STX,10,2,env[n])
    # Runtime-owned Clock syscall, signed Unix timestamp, never instruction input.
    clock=a.alloc(40)
    op(MOV,1,10);op(ADDI,1,i=clock);op(CALL,i=GET_CLOCK-(1<<32))
    jmp(JNEI,0,0,"bad",0)
    op(LDX,2,10,clock+32);jmp(JSLTI,2,0,"bad",0);op(STX,10,2,env["now"])
    a.block(functions["priceError"].body,env,("priceError",))
    op(EXIT)
    a.label("trap")
    a.label("bad");op(MOVI,0,i=1);op(EXIT)
    return elf(a.code())

if __name__=="__main__":
    (ROOT/"runtime_gate.so").write_bytes(compile_gate())
