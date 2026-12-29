"""Crust P1: typed portable IR and pure fixture semantics."""
from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import json
import re
from crust import parse

class Target(str, Enum):
    EDGE = "solana.edgenet"
    BTC = "bitcoin.fixture"
    ETH = "ethereum.fixture"
    ZEC = "zcash.fixture"

@dataclass(frozen=True)
class Profile:
    asset: str
    evidence: str
    executes: bool

PROFILES = {
    Target.EDGE: Profile("sol", "finalized", True),
    Target.BTC: Profile("btc", "depth_fixture", False),
    Target.ETH: Profile("eth", "finalized_fixture", False),
    Target.ZEC: Profile("zec", "transparent_depth_fixture", False),
}

def identifier(s):
    if not isinstance(s,str) or not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,96}",s):
        raise ValueError("invalid identifier")

@dataclass(frozen=True)
class Amount:
    atoms: int
    def __post_init__(self):
        if type(self.atoms) is not int or not 0 < self.atoms < 2**64:
            raise ValueError("expected positive u64 amount")

@dataclass(frozen=True)
class Policy:
    """Portable core. Chain and asset are selected by the target profile."""
    name: str
    amount: Amount
    def __post_init__(self):
        identifier(self.name)
        if type(self.amount) is not Amount: raise ValueError("expected Amount")

@dataclass(frozen=True)
class Quote:
    request: str
    recipient: str
    def __post_init__(self):
        identifier(self.request)
        identifier(self.recipient)

@dataclass(frozen=True)
class Evidence:
    target: Target
    receipt_id: str
    request: str
    recipient: str
    asset: str
    amount: Amount
    evidence_kind: str
    def __post_init__(self):
        if type(self.target) is not Target or type(self.amount) is not Amount:
            raise ValueError("untyped evidence")
        for item in (self.receipt_id,self.request,self.recipient,self.asset,self.evidence_kind):
            identifier(item)

@dataclass(frozen=True)
class State:
    # Immutable and canonical: each entry consumes one target-scoped receipt.
    used: tuple = ()

def lower(source):
    name, atoms = parse(source)
    return Policy(name, Amount(atoms)), Target.EDGE

def validate_fixture(target, e):
    if type(target) is not Target or type(e) is not Evidence:
        return False
    p = PROFILES[target]
    return (e.target is target and e.asset == p.asset and
            e.evidence_kind == p.evidence)

def step(policy, target, quote, evidence, state=State(), *, mode="fixture"):
    if mode != "fixture":
        raise NotImplementedError("Live adapters are disabled")
    if (type(target) is not Target or type(policy) is not Policy or
        type(quote) is not Quote or type(evidence) is not Evidence or type(state) is not State):
        raise ValueError("invalid execution inputs")
    if not validate_fixture(target,evidence): return state,"invalid_evidence"
    if not PROFILES[target].executes: return state,"interface_only"
    if (quote.request,quote.recipient,policy.amount)!=(evidence.request,evidence.recipient,evidence.amount):
        return state,"quote_mismatch"
    key=(target.value,evidence.receipt_id)
    if key in state.used: return state,"already_consumed"
    return State(tuple(sorted((*state.used,key)))),"accepted"

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()

def evaluate(policy,target,quote,evidence,state=State()):
    next_state,verdict=step(policy,target,quote,evidence,state)
    receipt={"schema":"crust/verification-receipt/v1","mode":"fixture",
             "target":target.value,"verdict":verdict,
             "claim":"crust-fixture-transition/v1",
             "policy_sha256":digest(asdict(policy)),
             "quote_sha256":digest(asdict(quote)),
             "evidence_sha256":digest(asdict(evidence)),
             "pre_state_sha256":digest(asdict(state)),
             "post_state_sha256":digest(asdict(next_state)),
             "kernel_proof":"not_attached","chain_anchor":"none"}
    return next_state,receipt

def recheck(receipt, policy, target, quote, evidence, state=State()):
    """Reproduce a fixture receipt; never treat a hash or verdict as a proof."""
    _, expected = evaluate(policy,target,quote,evidence,state)
    return type(receipt) is dict and receipt == expected

if __name__ == "__main__":
    from pathlib import Path
    import argparse
    parser=argparse.ArgumentParser(description="Execute the Crust EdgeNet fixture twice.")
    parser.add_argument("policy",type=Path)
    args=parser.parse_args()
    p,t=lower(args.policy.read_text())
    q=Quote("demo:request","demo:recipient")
    e=Evidence(t,"demo:receipt",q.request,q.recipient,"sol",p.amount,"finalized")
    state, first=evaluate(p,t,q,e)
    _, second=evaluate(p,t,q,e,state)
    print(json.dumps({"first":first,"replay":second},indent=2))
