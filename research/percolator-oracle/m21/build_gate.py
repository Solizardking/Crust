"""Offline M21 receiver-layout read-only canary. Never deploy this research ELF."""
from pathlib import Path
from compiler.spec import check_spec,parse_spec_source
from compiler.sbpf_finance_wide import elf
from compiler.sbpf_x402_release import (Kernel,align8,MAX_PERMITTED_DATA_INCREASE,KEY,OWNER,LEN,DATA,
    MOV,MOVI,ADDI,LDX,LDXB,STX,CALL,GET_CLOCK,JNEI,JNE,EXIT)
from solders.pubkey import Pubkey

ROOT=Path(__file__).parent
ADDRESS="7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE"
OWNER_ID="rec5EKMGg6MxZYaMdyBfgwp4d5rB9T1VQH5pJv5LtFJ"
FEED=bytes.fromhex("ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d")
DISCRIM=bytes.fromhex("22f123639d7ef4cd")
SIZE=134 # Full 133-byte serialization in observed fixed 134-byte allocation.
JSLTI,LSHI,OR=0xc5,0x67,0x4f

def compile_gate():
    functions={f.name:f for f in check_spec(parse_spec_source((ROOT/"receiver_policy.crust").read_text())).helpers}
    a=Kernel(functions)
    op,jmp=a.op,a.jmp
    params=("sourceMatches","feedMatches","now","observed","price","confidence")
    env={n:a.alloc(8) for n in params}
    op(MOV,9,1)
    op(LDX,2,9,0);jmp(JNEI,2,0,"bad",1)
    op(LDXB,2,9,8);jmp(JNEI,2,0,"bad",255)
    # Reject executable or writable input accounts.
    for off in (2,3):
        op(LDXB,2,9,8+off);jmp(JNEI,2,0,"bad",0)
    op(LDX,2,9,8+LEN);jmp(JNEI,2,0,"bad",SIZE)
    tail=8+DATA+align8(SIZE)+MAX_PERMITTED_DATA_INCREASE+8
    op(LDX,2,9,tail);jmp(JNEI,2,0,"bad",0)
    for pos,raw in ((8+KEY,bytes(Pubkey.from_string(ADDRESS))),(8+OWNER,bytes(Pubkey.from_string(OWNER_ID))),(8+DATA,DISCRIM)):
        for i in range(0,len(raw),8):
            op(LDX,2,9,pos+i);a.const(3,int.from_bytes(raw[i:i+8],"little"));jmp(JNE,2,3,"bad")
    def match_bytes(off,raw):
        for i,v in enumerate(raw):
            op(LDXB,2,9,8+DATA+off+i);jmp(JNEI,2,0,"bad",v)
    match_bytes(40,b"\x01")
    match_bytes(41,FEED)
    match_bytes(89,b"\xf8\xff\xff\xff") # signed exponent -8
    # Only Full shape; no assumptions about the trailing account-allocation padding.
    def read_u64(off):
        op(MOVI,2,i=0)
        for i in range(8):
            op(LDXB,3,9,8+DATA+off+i)
            if i: op(LSHI,3,i=i*8)
            op(OR,2,3)
    for n in ("sourceMatches","feedMatches"):
        op(MOVI,2,i=1);op(STX,10,2,env[n])
    for n,off in (("observed",93),("price",73),("confidence",81)):
        read_u64(off)
        if n!="confidence":jmp(JSLTI,2,0,"bad",0)
        op(STX,10,2,env[n])
    clock=a.alloc(40)
    op(MOV,1,10);op(ADDI,1,i=clock);op(CALL,i=GET_CLOCK-(1<<32))
    jmp(JNEI,0,0,"bad",0)
    op(LDX,2,10,clock+32);jmp(JSLTI,2,0,"bad",0);op(STX,10,2,env["now"])
    a.block(functions["priceError"].body,env,("priceError",))
    op(EXIT)
    a.label("trap");a.label("bad");op(MOVI,0,i=1);op(EXIT)
    return elf(a.code())
