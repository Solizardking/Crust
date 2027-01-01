"""Experimental source-shape lowering for a bounded no-account log preview.

Not the general compiler, not the SPL Memo ABI. Ordinary local fixtures only.
"""
import struct
from compiler import ast_nodes as A
from compiler.interp import load_module
from compiler.errors import CompileError


def _bound(source):
    module = load_module(source)
    if len(module.items) != 1 or not isinstance(module.items[0], A.FnDecl):
        raise CompileError('one length predicate required')
    fn = module.items[0]
    if len(fn.params) != 1 or fn.params[0][1] != 'u64' or fn.ret_type != 'bool' or fn.body.stmts:
        raise CompileError('one u64 length predicate required')
    name=fn.params[0][0]
    expr=fn.body.tail
    if not isinstance(expr,A.BinOp) or expr.op!='&&':
        raise CompileError('bounded length predicate required')
    limits=[]
    for node,op in ((expr.left,'>='),(expr.right,'<=')):
        if (not isinstance(node,A.Compare) or len(node.ops)!=1 or node.ops[0][0]!=op or not isinstance(node.first,A.Ident) or node.first.name!=name or not isinstance(node.ops[0][1],A.IntLit)):
            raise CompileError('explicit integer bounds required')
        limits.append(node.ops[0][1].value)
    if limits[0]!=1 or not 1<=limits[1]<=64:
        raise CompileError('only nonempty bounds up to 64 supported')
    return limits[1]


def compile_preview(source):
    maximum=_bound(source)
    # Ordinary no-account invocation layout; log the caller bytes via runtime.
    rows=((0x79,2,1,0,0),(0x55,2,0,8,0),
          (0x79,2,1,8,0),(0x15,2,0,6,0),
          (0x25,2,0,5,maximum),(0x07,1,0,0,16),
          (0x85,0,0,0,0x207559BD),(0xb7,0,0,0,0),
          (0x95,0,0,0,0),(0xb7,0,0,0,1),(0x95,0,0,0,0))
    # Branch targets are the common refusal block at row 9.
    rows=list(rows)
    for i in (1,3,4):
        op,dst,src,_,imm=rows[i]
        rows[i]=(op,dst,src,9-i-1,imm)
    code=b''.join(struct.pack('<BBhi',op,dst|(src<<4),off,imm) for op,dst,src,off,imm in rows)
    base=1<<32
    header=struct.pack('<16sHHIQQQIHHHHHH',b'\x7fELF\x02\x01\x01',3,247,1,base,64,0,3,64,56,1,0,0,0)
    return header+struct.pack('<IIQQQQQQ',1,1,120,base,base,len(code),len(code),8)+code
