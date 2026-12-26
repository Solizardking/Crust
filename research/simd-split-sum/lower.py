"""Research-only AST-gated AVX2 template lowering for one exact scalar reduction step.
No change to the production compiler; array storage and driver are host C.
"""
import sys
from pathlib import Path
from compiler import ast_nodes as A
from compiler.parser import parse_source
from compiler.typecheck import check_module

def accepts(source):
    m=parse_source(source); check_module(m)
    fs=[x for x in m.items if isinstance(x,A.FnDecl)]
    f=next((x for x in fs if x.name=='add_u32'),None)
    if f is None or f.params!=[('acc','u64'),('x','u64')] or f.ret_type!='u64':return False
    b=f.body
    if len(b.stmts)!=1 or not isinstance(b.stmts[0],A.ExprStmt):return False
    g=b.stmts[0].expr
    if not isinstance(g,A.Call) or g.name!='assert' or len(g.args)!=1:return False
    g=g.args[0]
    if not isinstance(g,A.Compare) or not isinstance(g.first,A.Ident) or g.first.name!='x' or len(g.ops)!=1:return False
    op,v=g.ops[0]
    if op!='<=' or not isinstance(v,A.IntLit) or v.value!=4294967295:return False
    t=b.tail
    return isinstance(t,A.BinOp) and t.op=='+' and isinstance(t.left,A.Ident) and t.left.name=='acc' and isinstance(t.right,A.Ident) and t.right.name=='x'

if __name__=='__main__':
    p=Path(__file__).parent
    if not accepts((p/'split.crust').read_text()): raise SystemExit('unsupported scalar reduction AST')
    assert not accepts((p/'split.crust').read_text().replace('acc + x','acc - x'))
    assert not accepts((p/'split.crust').read_text().replace('4294967295','65535'))
    # Host template includes exact widening control and benchmark; only the matched reduction selects split lowering.
    Path(sys.argv[1]).write_text((p/'bench.c').read_text())
    print('AST gate accepted exact reduction; 2 semantic mutations refused')
