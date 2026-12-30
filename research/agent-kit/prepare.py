"""Owner-invoked compile/prove preview. No deployment, network, or key handling."""
import argparse
import hashlib
import json
from pathlib import Path
from crust_sdk import prove


def prepare(source: Path, output: Path):
    # Explicit local owner invocation only; not exposed as an arbitrary MCP tool.
    if source.suffix != '.crust' or output.exists():
        raise ValueError('provide a .crust source and a new output directory')
    build = prove(source)
    artifacts = build.save(output)
    receipt = {'schema':'crust.agent-kit.deploy-preparation/v1','network_target':'devnet',
               'proof_scope':'Crust scoped source/compiled byte rules; external review needed',
               'program':build.name,'source_sha256':build.receipt['source_sha256'], 'elf_sha256':build.sha256,
               'artifacts':{p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts},
               'owner_approval_required':True,'signed':False,'broadcast':False,'deployed':False,
               'lean_model_status':'not_checked_by_this_command'}
    (output/'deployment-preview.json').write_text(json.dumps(receipt, indent=2)+'\n')
    return receipt

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source',type=Path); ap.add_argument('output',type=Path)
    args=ap.parse_args(); print(json.dumps(prepare(args.source,args.output),indent=2))
