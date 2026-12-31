#!/usr/bin/env python3
"""Measurement code for the PO-GP-03 catalog provenance manifest.

Every number the manifest reports is derived here from the pinned M8 receipt
files. Nothing in this module touches the network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter

SCHEMA = "crust/po-gp-03-catalog-provenance-manifest/v1"
RESULTS_SCHEMA = "crust/po-gp-03-catalog-provenance-check/v1"

PIN_COMMIT = "0df2e45e6a240a2781a5a1098e4440009c731646"
PIN_REF = "research/percolator-oracle-m11-candidate-dec29"
PIN_NOTE = (
    "The M8 receipts are not on main. They sit on the percolator-oracle "
    "research stack; this commit is the head the manifest was measured from."
)

M8 = "research/percolator-oracle/m8"

INPUTS = (
    ("receipt", M8 + "/receipt.json",
     "M8 venue discovery receipt: declared market counts and raw response digest"),
    ("backpack_index", M8 + "/backpack-index.json",
     "derived Backpack market index, the only M8 payload whose bytes are in the repository"),
    ("capture_review", M8 + "/independent-owner-capture-review.json",
     "offline review of the two owner-provided public RPC captures"),
    ("issuer_seed", M8 + "/issuer-identity-seed.json",
     "issuer-published Solana mint identities, reviewed subset"),
    ("mint_observation", M8 + "/owner-mac-issuer-mint-observation.json",
     "owner-reported getMultipleAccounts summary for the six issuer mints"),
    ("rpc_baseline", M8 + "/owner-mac-rpc-baseline.json",
     "owner-reported USDC mint baseline"),
    ("independent_review", M8 + "/INDEPENDENT-REVIEW.md",
     "review note that restates the Backpack counts in prose"),
    ("market_catalog", M8 + "/MARKET-CATALOG.md",
     "catalog qualification note; carries the out-of-scope M7 digest"),
)

# Digests the M8 receipts declare, with the artifact each one belongs to.
DIGEST_REFS = (
    ("backpack_raw_response", "receipt", "/backpack/response_sha256",
     "Backpack GET https://api.backpack.exchange/api/v1/markets response body"),
    ("capture_usdc_finalized", "capture_review", "/captures/0/sha256",
     "owner-provided capture usdc-finalized.json, slot 487439930"),
    ("capture_issuer_mints", "capture_review", "/captures/1/sha256",
     "owner-provided capture issuer-mints.json, slot 487440762"),
    ("rpc_baseline_finalized", "rpc_baseline", "/finalized_rpc_response_sha256",
     "finalized RPC response for the USDC mint, slot 487439930"),
    ("rpc_baseline_earlier_cli", "rpc_baseline", "/earlier_cli_capture_sha256",
     "earlier CLI capture of the same USDC mint, no slot recorded"),
    ("mint_observation_response", "mint_observation", "/response_sha256",
     "getMultipleAccounts response covering the six issuer mints, slot 487440762"),
)

# Prose sentence in INDEPENDENT-REVIEW.md that restates the counts.
_NUM = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
REVIEW_RE = re.compile(
    r"matched SHA-256 (?P<sha>[0-9a-f]{64}) and the (?P<distinct_symbols>" + _NUM + r") unique symbols, "
    r"(?P<perp>" + _NUM + r") PERP, (?P<spot>" + _NUM + r") SPOT, "
    r"(?P<stock>" + _NUM + r") STOCK, (?P<index>" + _NUM + r") INDEX and "
    r"(?P<unclassified>" + _NUM + r") unclassified rows; "
    r"(?P<visible>" + _NUM + r") visible, (?P<hidden>" + _NUM + r") hidden"
)

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

LIMITATIONS = [
    "The manifest reconciles what the M8 receipts declare against what the repository actually holds. It does not re-query any venue, RPC endpoint or issuer page, and it authenticates no source.",
    "Four distinct digests are declared by the M8 receipts and none of the four byte streams is in the repository, so those digests are recorded, not verified. They stay unverified until someone supplies the bytes.",
    "The derived index digest is not the raw response digest. The two are different artifacts and the manifest refuses to treat them as one.",
    "The issuer mint correspondence is owner-reported. The manifest checks that two repository files agree on the same six symbol and mint pairs. Agreement is not independent RPC replay.",
    "Coverage is not established for Raydium or Sunrise, and the manifest records that as a missing page rather than a zero.",
    "Counts are metadata counts only. No price, eligibility, liquidity, market session or execution claim is made or implied.",
    "The builder and the checker share the measurement module. A defect present in both would agree with itself. The checker therefore also re-parses every declared number from the receipts, so a wrong manifest number and a wrong receipt number are caught separately.",
    "The pin is a commit on a research branch. If that branch is deleted before the stack merges, the commit stays reachable through the open pull request, and the recorded digests still identify the exact bytes.",
]


def sha256_hex(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob_sha1(raw):
    header = b"blob %d\0" % len(raw)
    return hashlib.sha1(header + raw).hexdigest()


def number(token):
    token = token.strip().lower()
    if token.isdigit():
        return int(token)
    if token in WORDS:
        return WORDS[token]
    raise ValueError("not a number: %r" % token)


class Input:
    """One pinned file, measured from its bytes."""

    def __init__(self, key, path, role, raw):
        self.key = key
        self.path = path
        self.role = role
        self.raw = raw
        self.bytes = len(raw)
        self.sha256 = sha256_hex(raw)
        self.git_blob_sha1 = git_blob_sha1(raw)
        self.text = raw.decode("utf-8")
        self._json = None

    @property
    def json(self):
        if self._json is None:
            self._json = json.loads(self.text)
        return self._json

    def record(self):
        return {
            "key": self.key,
            "path": self.path,
            "role": self.role,
            "bytes": self.bytes,
            "sha256": self.sha256,
            "git_blob_sha1": self.git_blob_sha1,
        }


def load(root):
    """Read the pinned inputs under root. Returns (inputs, missing_keys)."""
    inputs = {}
    missing = []
    for key, rel, role in INPUTS:
        path = os.path.join(root, rel) if root else None
        if path and os.path.isfile(path):
            with open(path, "rb") as handle:
                inputs[key] = Input(key, rel, role, handle.read())
        else:
            missing.append(key)
    return inputs, missing


def claims(inputs):
    """Every number the receipts declare, with its source pointer."""
    out = {}

    def put(name, value, key, pointer):
        out[name] = {"value": value, "source": "%s#%s" % (inputs[key].path, pointer)}

    receipt = inputs["receipt"].json["backpack"]
    put("rows", receipt["rows"], "receipt", "/backpack/rows")
    put("distinct_symbols", receipt["distinct_symbols"], "receipt", "/backpack/distinct_symbols")
    for name, value in receipt["market_types"].items():
        put("market_type:" + name, value, "receipt", "/backpack/market_types/" + name)
    for name, value in receipt["rwa_market_types"].items():
        put("rwa:" + name, value, "receipt", "/backpack/rwa_market_types/" + name)
    put("visible", receipt["visible"], "receipt", "/backpack/visible")
    put("hidden", receipt["hidden"], "receipt", "/backpack/hidden")

    put("index_declared_count", inputs["backpack_index"].json["count"],
        "backpack_index", "/count")

    review = inputs["capture_review"].json
    put("review_sha256_matches", review["sha256_matches"], "capture_review", "/sha256_matches")
    put("review_mint_metadata_matches", review["mint_metadata_matches"],
        "capture_review", "/mint_metadata_matches")
    for position, capture in enumerate(review["captures"]):
        put("capture_mints:%d" % position, capture["mints"],
            "capture_review", "/captures/%d/mints" % position)

    observation = inputs["mint_observation"].json
    put("observed_mints", observation["observed_mints"], "mint_observation", "/observed_mints")
    return out


def recomputed(inputs):
    """Numbers derived from repository bytes. name -> (value, method)."""
    index = inputs["backpack_index"].json
    items = index["items"]
    symbols = [item["symbol"] for item in items]
    market_types = Counter(item["marketType"] for item in items)
    rwa = Counter(
        "unclassified" if item.get("rwaMarketType") is None else item["rwaMarketType"]
        for item in items
    )
    visible = sum(1 for item in items if item.get("visible") is True)
    hidden = sum(1 for item in items if item.get("visible") is False)

    out = {
        "rows": (len(items), "len(backpack-index items)"),
        "distinct_symbols": (len(set(symbols)), "len(set(symbol))"),
        "index_declared_count": (index.get("count"), "backpack-index count field"),
        "visible": (visible, "count(visible is true)"),
        "hidden": (hidden, "count(visible is false)"),
    }
    for name, value in sorted(market_types.items()):
        out["market_type:" + name] = (value, "count(marketType == %s)" % name)
    for name, value in sorted(rwa.items()):
        out["rwa:" + name] = (
            value, "count(rwaMarketType == %s, null counted as unclassified)" % name)
    out["observed_mints"] = (
        len(inputs["mint_observation"].json["entries"]),
        "len(mint observation entries)")
    out["review_mint_metadata_matches"] = (
        sum(capture["mints"] for capture in inputs["capture_review"].json["captures"]),
        "sum(capture mints)")
    return out


CLAIM_ONLY = {
    "review_sha256_matches": (
        "the count of capture digests that matched at review time needs the capture "
        "bytes, which are not in the repository"),
    "capture_mints:0": (
        "the per capture mint count is restated from the capture review; recomputing it "
        "needs the capture bytes"),
    "capture_mints:1": (
        "the per capture mint count is restated from the capture review; recomputing it "
        "needs the capture bytes"),
}

DECIMALS_FIELDS = ("rpc_reported_decimals", "decimals")


def build_counts(inputs):
    declared = claims(inputs)
    derived = recomputed(inputs)
    counts = []
    for name in sorted(declared):
        record = {"name": name, "declared": declared[name], "recomputed": None,
                  "status": "claim_only"}
        if name in CLAIM_ONLY:
            record["note"] = CLAIM_ONLY[name]
        elif name in derived:
            value, method = derived[name]
            record["recomputed"] = {"value": value, "method": method}
            record["status"] = "match" if value == declared[name]["value"] else "mismatch"
        counts.append(record)
    return counts


def parse_review_prose(inputs):
    """Pull the counts restated in INDEPENDENT-REVIEW.md prose."""
    text = inputs["independent_review"].text
    match = REVIEW_RE.search(text)
    if not match:
        raise ValueError(
            "INDEPENDENT-REVIEW.md no longer contains the count sentence this "
            "manifest reconciles; update the manifest before trusting it")
    groups = match.groupdict()
    return {
        "sha256": groups["sha"],
        "distinct_symbols": number(groups["distinct_symbols"]),
        "market_type:PERP": number(groups["perp"]),
        "market_type:SPOT": number(groups["spot"]),
        "rwa:STOCK": number(groups["stock"]),
        "rwa:INDEX": number(groups["index"]),
        "rwa:unclassified": number(groups["unclassified"]),
        "visible": number(groups["visible"]),
        "hidden": number(groups["hidden"]),
    }


def _symbol_mints(entries):
    return {entry["symbol"]: entry["mint"] for entry in entries}


def inv_rows_sum_market_types(inputs):
    derived = recomputed(inputs)
    total = sum(value for name, (value, _) in derived.items()
                if name.startswith("market_type:"))
    detail = " + ".join("%s %d" % (name.split(":", 1)[1], value)
                        for name, (value, _) in sorted(derived.items())
                        if name.startswith("market_type:"))
    return total, derived["rows"][0], detail


def inv_rows_sum_rwa(inputs):
    derived = recomputed(inputs)
    total = sum(value for name, (value, _) in derived.items() if name.startswith("rwa:"))
    detail = " + ".join("%s %d" % (name.split(":", 1)[1], value)
                        for name, (value, _) in sorted(derived.items())
                        if name.startswith("rwa:"))
    return total, derived["rows"][0], detail


def inv_rows_sum_visibility(inputs):
    derived = recomputed(inputs)
    return (derived["visible"][0] + derived["hidden"][0], derived["rows"][0],
            "visible + hidden")


def inv_issuer_symbols_agree(inputs):
    seed = _symbol_mints(inputs["issuer_seed"].json["entries"])
    observed = _symbol_mints(inputs["mint_observation"].json["entries"])
    return (len(set(seed) & set(observed)), len(set(seed) | set(observed)),
            "shared symbols out of the union")


def inv_issuer_mints_agree(inputs):
    seed = _symbol_mints(inputs["issuer_seed"].json["entries"])
    observed = _symbol_mints(inputs["mint_observation"].json["entries"])
    agreed = sum(1 for symbol, mint in seed.items() if observed.get(symbol) == mint)
    return agreed, len(seed), "identical symbol to mint pairs"


def inv_issuer_decimals_uniform(inputs):
    entries = inputs["mint_observation"].json["entries"]
    field = None
    for candidate in DECIMALS_FIELDS:
        if entries and candidate in entries[0]:
            field = candidate
            break
    if field is None:
        return 0, len(entries), "no decimals field on the observation entries"
    six = sum(1 for entry in entries if entry.get(field) == 6)
    return six, len(entries), "entries reporting 6 decimals in %s" % field


def inv_capture_mint_total(inputs):
    review = inputs["capture_review"].json
    total = sum(capture["mints"] for capture in review["captures"])
    return total, review["mint_metadata_matches"], "sum(capture mints) vs declared matches"


def inv_digest_agreement_usdc(inputs):
    review = inputs["capture_review"].json
    baseline = inputs["rpc_baseline"].json
    same = review["captures"][0]["sha256"] == baseline["finalized_rpc_response_sha256"]
    return (1 if same else 0), 1, "USDC digest identical in two files"


def inv_digest_agreement_issuer(inputs):
    review = inputs["capture_review"].json
    observation = inputs["mint_observation"].json
    same = review["captures"][1]["sha256"] == observation["response_sha256"]
    return (1 if same else 0), 1, "issuer mints digest identical in two files"


def inv_index_not_raw(inputs):
    index_digest = inputs["backpack_index"].sha256
    raw_digest = inputs["receipt"].json["backpack"]["response_sha256"]
    return (1 if index_digest != raw_digest else 0), 1, "derived index digest differs from the raw response digest"


def inv_review_prose_counts(inputs):
    prose = parse_review_prose(inputs)
    derived = recomputed(inputs)
    agreed = 0
    total = 0
    for name, value in sorted(prose.items()):
        if name == "sha256":
            continue
        total += 1
        expected = derived[name][0] if name in derived else 0
        if expected == value:
            agreed += 1
    return agreed, total, "prose counts equal recomputed counts"


def inv_review_prose_digest(inputs):
    prose = parse_review_prose(inputs)
    receipt = inputs["receipt"].json["backpack"]["response_sha256"]
    return (1 if prose["sha256"] == receipt else 0), 1, "prose digest equals the receipt digest"


INVARIANTS = (
    ("rows_sum_market_types", "PERP plus SPOT equals the row count", inv_rows_sum_market_types),
    ("rows_sum_rwa", "the RWA classes plus unclassified equal the row count", inv_rows_sum_rwa),
    ("rows_sum_visibility", "visible plus hidden equals the row count", inv_rows_sum_visibility),
    ("issuer_symbols_agree", "the seed and the observation cover the same symbols", inv_issuer_symbols_agree),
    ("issuer_mints_agree", "the seed and the observation pair the same symbols with the same mints", inv_issuer_mints_agree),
    ("issuer_decimals_uniform", "every observed issuer mint reports six decimals", inv_issuer_decimals_uniform),
    ("capture_mint_total", "the capture mint counts sum to the declared metadata matches", inv_capture_mint_total),
    ("digest_agreement_usdc", "the USDC capture digest is declared identically in two files", inv_digest_agreement_usdc),
    ("digest_agreement_issuer", "the issuer capture digest is declared identically in two files", inv_digest_agreement_issuer),
    ("index_not_raw", "the derived index digest is not the raw response digest", inv_index_not_raw),
    ("review_prose_counts", "the review prose counts equal the recomputed counts", inv_review_prose_counts),
    ("review_prose_digest", "the review prose digest equals the receipt digest", inv_review_prose_digest),
)

INVARIANT_BY_ID = {entry[0]: entry for entry in INVARIANTS}


def build_invariants(inputs):
    out = []
    for name, statement, function in INVARIANTS:
        left, right, detail = function(inputs)
        out.append({
            "id": name,
            "statement": statement,
            "lhs": left,
            "rhs": right,
            "detail": detail,
            "status": "match" if left == right else "mismatch",
        })
    return out


def _pointer(document, pointer):
    node = document
    for part in pointer.strip("/").split("/"):
        if part == "":
            continue
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def build_digests(inputs):
    groups = {}
    for name, key, pointer, artifact in DIGEST_REFS:
        digest = _pointer(inputs[key].json, pointer)
        group = groups.setdefault(digest, {
            "id": name,
            "sha256": digest,
            "artifact": artifact,
            "declared_in": [],
            "bytes_in_repository": False,
            "verification": "recorded_only",
        })
        group["declared_in"].append("%s#%s" % (inputs[key].path, pointer))
    out = []
    for digest in sorted(groups):
        group = groups[digest]
        group["declared_in"].sort()
        group["closure"] = (
            "supply the byte stream and rerun check_manifest.py --capture-dir with a "
            "file named <id>.bin; the digest then verifies instead of being recorded")
        out.append(group)
    return out


MONEY_FACING_KEYS = (
    "price_source_qualified",
    "market_activation",
    "raw_capture_requeried",
    "percolator_compatibility",
    "raydium_pool_verified",
    "sunrise_listing_verified",
    "authenticated_price_source",
    "live_market_qualified",
    "independent_raw_replay",
    "complete_catalog",
    "oracle_price_authenticated",
    "market_qualified",
    "oracle_price_verified",
)


def _walk_booleans(node, pointer, path, out):
    if isinstance(node, dict):
        for key in sorted(node):
            child = pointer + "/" + key
            value = node[key]
            if isinstance(value, bool):
                out.append({"source": "%s#%s" % (path, child), "key": key, "value": value})
            elif isinstance(value, (dict, list)):
                _walk_booleans(value, child, path, out)
    elif isinstance(node, list):
        for position, value in enumerate(node):
            child = pointer + "/" + str(position)
            if isinstance(value, bool):
                out.append({"source": "%s#%s" % (path, child), "key": "[%d]" % position, "value": value})
            elif isinstance(value, (dict, list)):
                _walk_booleans(value, child, path, out)


def build_scope(inputs):
    inventory = []
    for key in ("receipt", "capture_review", "issuer_seed", "mint_observation", "rpc_baseline"):
        _walk_booleans(inputs[key].json, "", inputs[key].path, inventory)
    inventory.sort(key=lambda entry: (entry["source"], entry["key"]))

    money = []
    for entry in inventory:
        if entry["key"] in MONEY_FACING_KEYS:
            money.append({"source": entry["source"], "key": entry["key"],
                          "value": entry["value"], "expect": False})
    money.sort(key=lambda entry: (entry["source"], entry["key"]))

    seed = inputs["issuer_seed"].json
    observation = inputs["mint_observation"].json
    seed_flags = [entry.get("rpc_corroborated") for entry in seed["entries"]]
    disagreements = [{
        "id": "seed_rpc_flag_superseded",
        "statement": (
            "the seed marks every issuer mint as not RPC corroborated while the later "
            "mint observation reports the same six mints observed over RPC"),
        "seed_rpc_corroborated": seed_flags,
        "seed_complete": seed.get("complete"),
        "observation_owner_rpc_observed": observation.get("owner_rpc_observed"),
        "observation_independent_raw_replay": observation.get("independent_raw_replay"),
        "resolution": (
            "both records are kept. The observation is owner reported and not "
            "independently replayed, so it raises the evidence level without settling it"),
        "status": "recorded_disagreement",
    }]
    return {"inventory": inventory, "money_facing": money, "disagreements": disagreements}


def build_missing_pages(inputs):
    receipt = inputs["receipt"].json
    pages = []
    for entry in build_digests(inputs):
        pages.append({
            "id": entry["id"],
            "kind": "absent_bytes",
            "artifact": entry["artifact"],
            "expected_sha256": entry["sha256"],
            "why": "the M8 receipts declare this digest and the repository does not hold the bytes",
            "consequence": "the digest is recorded, not recomputed; the count that depends on it stays claim only",
            "closure": entry["closure"],
        })
    pages.append({
        "id": "raydium_catalog",
        "kind": "unretrieved_source",
        "artifact": "Raydium V3 pool listing",
        "expected_sha256": None,
        "why": "the M8 receipt records %s for the public pool listing" % receipt["raydium"]["status"],
        "consequence": "Raydium coverage is not established and the manifest records no Raydium count",
        "closure": "a bounded snapshot with page counts, taken under the venue terms, plus its digests",
    })
    pages.append({
        "id": "sunrise_catalog",
        "kind": "unretrieved_source",
        "artifact": "Sunrise provider documentation and listing",
        "expected_sha256": None,
        "why": "the M8 receipt records %s" % receipt["sunrise"]["status"],
        "consequence": "Sunrise coverage is not established and the manifest records no Sunrise count",
        "closure": "a provider supplied catalog export with a documented revision",
    })
    return pages


def build_manifest(inputs, pin_commit=None, pin_ref=None):
    pin = {
        "commit": pin_commit or PIN_COMMIT,
        "ref": pin_ref or PIN_REF,
        "note": PIN_NOTE,
    }
    return {
        "schema": SCHEMA,
        "subject": {
            "slot": "PO-GP-03",
            "issue": 1128,
            "master": 1120,
            "milestone": "M8",
            "scope": ("reconcile the existing M8 public metadata receipt digests and counts "
                      "into a portable offline manifest with scope labels and missing page records"),
            "not_in_scope": [
                "live API queries",
                "authentication or authorization work",
                "price qualification",
                "market execution, signing or deployment",
            ],
        },
        "pin": pin,
        "inputs": [inputs[key].record() for key, _, _ in INPUTS],
        "counts": build_counts(inputs),
        "invariants": build_invariants(inputs),
        "digests": build_digests(inputs),
        "scope": build_scope(inputs),
        "missing_pages": build_missing_pages(inputs),
        "limitations": LIMITATIONS,
    }


def dump(document):
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
