#!/usr/bin/env python3
"""Stdlib-only validator for GOV-02 governance evidence reports. No network.

Implements every check declared in report.schema.json: required top-level
fields, slot const, date formats, source kind/status enums, source pin and
file SHA-256 metadata, entry required fields, claim_id pattern, evidence
class and kind enums, status enum, and non-empty limitations. On top of the
schema it enforces the taxonomy rules (passed claims need evidence detail;
SCOPED_PROOF needs assumptions). It does not implement generic JSON Schema
features beyond this schema (no $ref, no format checkers other than date).
"""
import json, re, sys, copy, datetime
CLASSES={"VERIFIED_CLAIM","SCOPED_PROOF","DOCUMENTED","UNVERIFIED_ASSERTION","FICTIONAL_FIXTURE","UNKNOWN"}
STATUSES={"passed","failed","not_run"}
EVIDENCE_KINDS={"reproduction","proof","documentation","attribution","fixture","missing"}
SOURCE_KINDS={"repo","docs","fixture"}
SOURCE_STATUSES={"draft","merged","published","fixture","unknown"}
def _date(v):
    try: datetime.date.fromisoformat(v); return True
    except Exception: return False
def validate(r):
    errs=[]
    if not isinstance(r,dict): return ["report must be an object"]
    for k in ("report_id","slot","generated","sources","entries","limitations"):
        if k not in r: errs.append(f"missing {k}")
    if not (isinstance(r.get("report_id"),str) and r["report_id"]): errs.append("report_id must be a non-empty string")
    if r.get("slot")!="GOV-02": errs.append("slot must be GOV-02")
    if not _date(r.get("generated") or ""): errs.append("generated must be a YYYY-MM-DD date")
    if not isinstance(r.get("sources"),list): errs.append("sources must be an array")
    for i,s in enumerate(r.get("sources") or []):
        if not isinstance(s,dict): errs.append(f"sources[{i}] must be an object"); continue
        for k in ("kind","locator","pin","accessed"):
            if k not in s: errs.append(f"sources[{i}]: missing {k}")
        if s.get("kind") not in SOURCE_KINDS: errs.append(f"sources[{i}]: bad kind")
        if not (isinstance(s.get("locator"),str) and s["locator"]): errs.append(f"sources[{i}]: empty locator")
        if not (isinstance(s.get("pin"),str) and s["pin"]): errs.append(f"sources[{i}]: empty pin")
        if not _date(s.get("accessed") or ""): errs.append(f"sources[{i}]: accessed must be a date")
        if "status" in s and s["status"] not in SOURCE_STATUSES: errs.append(f"sources[{i}]: bad status")
        for j,f in enumerate(s.get("files") or []):
            if not (isinstance(f,dict) and f.get("path")): errs.append(f"sources[{i}].files[{j}]: missing path")
            elif not re.fullmatch(r"[0-9a-f]{64}",f.get("sha256") or ""): errs.append(f"sources[{i}].files[{j}]: sha256 must be 64 lowercase hex")
    if not isinstance(r.get("entries"),list) or not r.get("entries"): errs.append("entries must be a non-empty array")
    for e in r.get("entries") or []:
        if not isinstance(e,dict): errs.append("entry must be an object"); continue
        cid=e.get("claim_id","?")
        for k in ("claim_id","statement","class","evidence","does_not_establish","status"):
            if k not in e: errs.append(f"{cid}: missing {k}")
        if not re.fullmatch(r"GOV02-[0-9]{3}",cid or ""): errs.append(f"{cid}: bad claim_id")
        if not (isinstance(e.get("statement"),str) and e["statement"]): errs.append(f"{cid}: empty statement")
        if e.get("class") not in CLASSES: errs.append(f"{cid}: bad class")
        if e.get("status") not in STATUSES: errs.append(f"{cid}: bad status")
        if not (e.get("does_not_establish") or "").strip(): errs.append(f"{cid}: empty does_not_establish")
        ev=e.get("evidence") or {}
        if not isinstance(ev,dict): errs.append(f"{cid}: evidence must be an object"); ev={}
        for k in ("kind","detail"):
            if k not in ev: errs.append(f"{cid}: evidence missing {k}")
        if ev.get("kind") not in EVIDENCE_KINDS: errs.append(f"{cid}: bad evidence kind")
        if "assumptions" in ev and not (isinstance(ev["assumptions"],list) and all(isinstance(a,str) for a in ev["assumptions"])):
            errs.append(f"{cid}: assumptions must be an array of strings")
        if e.get("class")=="UNVERIFIED_ASSERTION" and e.get("status")=="passed" and not (ev.get("detail") or "").strip():
            errs.append(f"{cid}: unverified assertion cannot pass without evidence")
        if e.get("class") in ("VERIFIED_CLAIM","SCOPED_PROOF") and e.get("status")=="passed" and not (ev.get("detail") or "").strip():
            errs.append(f"{cid}: passed {e.get('class')} needs evidence detail")
        if e.get("class")=="SCOPED_PROOF" and not ev.get("assumptions"):
            errs.append(f"{cid}: SCOPED_PROOF needs assumptions")
    lim=r.get("limitations")
    if not isinstance(lim,list) or not lim or not all(isinstance(x,str) and x for x in lim):
        errs.append("limitations must be a non-empty array of non-empty strings")
    return errs
def self_test():
    base=json.load(open("example-report.json"))
    assert not validate(base), validate(base)
    print("positive: example-report.json PASS")
    cases=[]
    def add(name,fn):
        c=copy.deepcopy(base); fn(c); cases.append((name,c))
    add("unverified-passed-no-evidence",lambda c:(c["entries"][2].update(status="passed"),c["entries"][2]["evidence"].update(detail="")))
    add("scoped-proof-no-assumptions",lambda c:c["entries"].append({"claim_id":"GOV02-005","statement":"x","class":"SCOPED_PROOF","evidence":{"kind":"proof","detail":"checker ok"},"does_not_establish":"y","status":"passed"}))
    add("empty-does-not-establish",lambda c:c["entries"][0].update(does_not_establish=""))
    add("missing-entry-field",lambda c:c["entries"][0].pop("statement"))
    add("bad-class",lambda c:c["entries"][0].update(**{"class":"PROVEN"}))
    add("bad-status",lambda c:c["entries"][0].update(status="ok"))
    add("bad-evidence-kind",lambda c:c["entries"][0]["evidence"].update(kind="vibes"))
    add("missing-source-pin",lambda c:c["sources"][2].pop("pin"))
    add("bad-source-kind",lambda c:c["sources"][0].update(kind="tweet"))
    add("bad-source-status",lambda c:c["sources"][2].update(status="final"))
    add("bad-file-sha256",lambda c:c["sources"][2]["files"][0].update(sha256="abc"))
    add("bad-generated-date",lambda c:c.update(generated="27-12-2026"))
    add("empty-entries",lambda c:c.update(entries=[]))
    add("empty-limitations",lambda c:c.update(limitations=[]))
    for name,c in cases:
        errs=validate(c)
        assert errs, name+" was NOT rejected"
        print(f"negative control {name}: correctly rejected ({errs[0]})")
    print("SELF-TEST PASS")
if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="--self-test": self_test()
    elif len(sys.argv)>1:
        errs=validate(json.load(open(sys.argv[1])))
        print("PASS" if not errs else "\n".join(errs)); sys.exit(1 if errs else 0)
    else: print(__doc__); sys.exit(2)
