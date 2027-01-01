#!/usr/bin/env python3
"""Offline tests for the multi-rail claim intake proposal. Standard library only. No network."""
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_claim as v  # noqa: E402

LEDGER = HERE.parent.parent / "bounties" / "ledger.json"
RAILS = json.loads((HERE / "rails.json").read_text())
OWNER = 1  # offline stand-in owner ID; not a real account

# Synthetic test addresses only. None of these is a contributor payout address.
SOL_A = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
SOL_B = "So11111111111111111111111111111111111111112"
EVM_A = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed"


def enabled_rails():
    r = copy.deepcopy(RAILS)
    for rail in r["rails"]:
        if rail["rail_id"] == "base-mainnet:USDC":
            rail["enabled"] = True  # test-only: exercises Base validation offline
    return r


class Base(unittest.TestCase):
    def setUp(self):
        self.ledger = json.loads(LEDGER.read_text())
        self.h = hashlib.sha256(LEDGER.read_bytes()).hexdigest()
        self.slots = {s["slot_id"]: s for s in self.ledger["slots"]}
        self.exempt = next(s for s in self.ledger["slots"] if s["status"] == "accepted" and s["claim_require_star_and_fork"] is False)
        self.required = next(s for s in self.ledger["slots"] if s["status"] == "accepted" and s["claim_require_star_and_fork"] is True)
        self.not_accepted = next(s for s in self.ledger["slots"] if s["status"] == "active" and s.get("contributor_id"))

    def intake(self, rails=None):
        return v.Intake(self.ledger, rails or RAILS, self.h, {OWNER})

    def req(self, slot, **kw):
        r = {"request_id": "t", "slot_id": slot["slot_id"], "github_id": slot["contributor_id"],
             "rail_id": "solana-mainnet:SOL", "chain": "solana-mainnet", "chain_id": "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
             "asset": "SOL", "token_id": None, "address": SOL_A, "address_type": "solana-base58-32",
             "idempotency_key": "idem-" + slot["slot_id"] + "-0001", "ledger_sha256": self.h}
        r.update(kw)
        return r

    def actor(self, slot):
        return {"github_id": slot["contributor_id"]}


class AddressChecks(Base):
    def test_keccak_and_eip55_vectors(self):
        self.assertEqual(v.keccak256(b"").hex(), "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470")
        for a in ["5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed", "fB6916095ca1df60bB79Ce92cE3Ea74c37c5d359",
                  "dbF03B407c01E7cD3CBea99509d93f8DDDC8C6FB", "D1220A0cf47c7B9Be7A2E6BA89F429762e7b9aDb"]:
            self.assertEqual(v.eip55(a.lower()), "0x" + a)

    def test_evm_rules(self):
        self.assertEqual(v.check_evm_address(EVM_A)[2]["eip55_checksum"], "valid")
        self.assertEqual(v.check_evm_address(EVM_A.lower())[2]["eip55_checksum"], "absent")
        bad = "0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAeD"
        self.assertEqual(v.check_evm_address(bad)[1], "evm_address_bad_eip55_checksum")
        self.assertEqual(v.check_evm_address("0x" + "0" * 40)[1], "evm_address_is_zero")
        self.assertEqual(v.check_evm_address(SOL_A)[1], "evm_address_format")

    def test_solana_rules(self):
        self.assertTrue(v.check_solana_address(SOL_A)[0])
        self.assertEqual(v.check_solana_address("11111111111111111111111111111111")[1], "solana_address_is_default_pubkey")
        self.assertEqual(v.check_solana_address("0OIl" + SOL_A[4:])[1], "solana_address_not_base58")
        self.assertEqual(v.check_solana_address(EVM_A)[1], "solana_address_not_base58")
        self.assertEqual(v.check_solana_address(SOL_A[:40])[1], "solana_address_not_32_bytes")


class IntakeRules(Base):
    def test_valid_sol_claim_is_review_only_never_paid(self):
        i = self.intake()
        r = i.submit(self.req(self.exempt), self.actor(self.exempt))
        self.assertEqual(r["decision"], "accepted_for_owner_review")
        self.assertIs(r["paid"], False)

    def test_valid_usdc_on_solana(self):
        i = self.intake()
        s = self.exempt
        r = i.submit(self.req(s, rail_id="solana-mainnet:USDC", asset="USDC", token_id="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"), self.actor(s))
        self.assertEqual(r["decision"], "accepted_for_owner_review")

    def test_star_fork_not_imposed_where_original_terms_exempt(self):
        i = self.intake()
        r1 = i.submit(self.req(self.exempt), self.actor(self.exempt))
        r2 = i.submit(self.req(self.required), self.actor(self.required))
        self.assertIs(r1["star_fork_required_by_original_terms"], False)
        self.assertIs(r2["star_fork_required_by_original_terms"], True)

    def test_base_rail_disabled_by_default(self):
        i = self.intake()
        s = self.exempt
        r = i.submit(self.req(s, rail_id="base-mainnet:USDC", chain="base-mainnet", chain_id="eip155:8453", asset="USDC",
                              token_id="0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", address=EVM_A, address_type="evm-eip55"), self.actor(s))
        self.assertEqual((r["decision"], r["reason"]), ("refused", "rail_disabled_pending_owner_approval"))

    def test_base_rail_validates_when_enabled_in_test(self):
        i = self.intake(enabled_rails())
        s = self.exempt
        ok = dict(rail_id="base-mainnet:USDC", chain="base-mainnet", chain_id="eip155:8453", asset="USDC",
                  token_id="0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", address=EVM_A, address_type="evm-eip55")
        self.assertEqual(i.submit(self.req(s, **ok), self.actor(s))["decision"], "accepted_for_owner_review")

    def test_wrong_chain_asset_token_or_address_type_refused(self):
        s = self.exempt
        cases = [
            (dict(chain="base-mainnet"), "rail_chain_mismatch"),
            (dict(chain_id="eip155:8453"), "rail_chain_id_mismatch"),
            (dict(asset="USDC"), "rail_asset_mismatch"),
            (dict(address_type="evm-eip55"), "rail_address_type_mismatch"),
            (dict(token_id="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"), "rail_token_id_mismatch"),
            (dict(rail_id="ethereum-mainnet:USDC"), "rail_not_allowlisted"),
        ]
        for kw, why in cases:
            with self.subTest(kw=kw):
                r = self.intake().submit(self.req(s, **kw), self.actor(s))
                self.assertEqual((r["decision"], r["reason"]), ("refused", why))

    def test_bridged_or_wrong_base_usdc_contract_refused(self):
        i = self.intake(enabled_rails())
        s = self.exempt
        r = i.submit(self.req(s, rail_id="base-mainnet:USDC", chain="base-mainnet", chain_id="eip155:8453", asset="USDC",
                              token_id="0x000000000000000000000000000000000000dEaD", address=EVM_A, address_type="evm-eip55"), self.actor(s))
        self.assertEqual(r["reason"], "rail_token_id_mismatch")

    def test_evm_address_on_solana_rail_refused(self):
        s = self.exempt
        r = self.intake().submit(self.req(s, address=EVM_A), self.actor(s))
        self.assertEqual(r["decision"], "refused")

    def test_access_control(self):
        s = self.exempt
        other = next(x for x in self.ledger["slots"] if x.get("contributor_id") and x["contributor_id"] != s["contributor_id"])
        r = self.intake().submit(self.req(s), {"github_id": other["contributor_id"]})
        self.assertEqual(r["reason"], "actor_not_slot_contributor")
        r = self.intake().submit(self.req(s, github_id=other["contributor_id"]), self.actor(s))
        self.assertEqual(r["reason"], "github_id_does_not_match_slot")
        r = self.intake().submit(self.req(s), {})
        self.assertEqual(r["reason"], "actor_not_slot_contributor")

    def test_slot_must_be_accepted_and_known(self):
        s = self.not_accepted
        r = self.intake().submit(self.req(s), self.actor(s))
        self.assertEqual(r["reason"], "slot_not_accepted")
        r = self.intake().submit(self.req(self.exempt, slot_id="NO-SUCH-SLOT"), self.actor(self.exempt))
        self.assertEqual(r["reason"], "unknown_slot")

    def test_ledger_snapshot_binding(self):
        s = self.exempt
        r = self.intake().submit(self.req(s, ledger_sha256="0" * 64), self.actor(s))
        self.assertEqual(r["reason"], "ledger_snapshot_mismatch")

    def test_idempotent_duplicate_and_key_reuse(self):
        i = self.intake()
        s = self.exempt
        first = i.submit(self.req(s), self.actor(s))
        again = i.submit(self.req(s), self.actor(s))
        self.assertEqual(first["decision"], "accepted_for_owner_review")
        self.assertEqual(again["decision"], "duplicate_ignored")
        reuse = i.submit(self.req(s, address=SOL_B), self.actor(s))
        self.assertEqual(reuse["reason"], "idempotency_key_reused_for_different_claim")
        self.assertEqual(len(i.history), 1)

    def test_replay_with_new_key_same_claim_is_duplicate(self):
        i = self.intake()
        s = self.exempt
        i.submit(self.req(s), self.actor(s))
        r = i.submit(self.req(s, idempotency_key="idem-replay-0002"), self.actor(s))
        self.assertEqual((r["decision"], r["reason"]), ("duplicate_ignored", "identical_claim_already_recorded"))

    def test_changed_claim_needs_owner_approval(self):
        i = self.intake()
        s = self.exempt
        i.submit(self.req(s), self.actor(s))
        ch = i.submit(self.req(s, address=SOL_B, idempotency_key="idem-change-0003"), self.actor(s))
        self.assertEqual(ch["decision"], "change_pending_owner_approval")
        self.assertEqual(i.claims[s["slot_id"]]["body"]["address"], SOL_A)  # not overwritten
        denied = i.approve_change(s["slot_id"], self.actor(s), ch["claim_digest"])
        self.assertEqual(denied["reason"], "only_owner_may_approve_change")
        stale = i.approve_change(s["slot_id"], {"github_id": OWNER, "role": "owner"}, "f" * 64)
        self.assertEqual(stale["reason"], "change_digest_mismatch")
        ok = i.approve_change(s["slot_id"], {"github_id": OWNER, "role": "owner"}, ch["claim_digest"])
        self.assertEqual(ok["decision"], "change_approved")
        self.assertEqual(i.claims[s["slot_id"]]["body"]["address"], SOL_B)
        self.assertEqual(i.history[-1]["event"], "change_approved_by_owner")

    def test_approved_claim_is_locked(self):
        i = self.intake()
        s = self.exempt
        i.submit(self.req(s), self.actor(s))
        self.assertEqual(i.owner_approve_claim(s["slot_id"], self.actor(s))["reason"], "only_owner_may_approve_claim")
        ap = i.owner_approve_claim(s["slot_id"], {"github_id": OWNER, "role": "owner"})
        self.assertEqual(ap["decision"], "claim_approved_not_paid")
        self.assertIs(ap["paid"], False)
        r = i.submit(self.req(s, address=SOL_B, idempotency_key="idem-after-approve-4"), self.actor(s))
        self.assertEqual(r["reason"], "approved_claim_locked_owner_must_reopen")

    def test_paid_slot_refused(self):
        led = copy.deepcopy(self.ledger)
        for s in led["slots"]:
            if s["slot_id"] == self.exempt["slot_id"]:
                s["status"] = "paid"
                s["tx_signature"] = "synthetic-test-only"
        i = v.Intake(led, RAILS, self.h, {OWNER})
        r = i.submit(self.req(self.exempt), self.actor(self.exempt))
        self.assertEqual(r["reason"], "slot_not_accepted")

    def test_missing_fields(self):
        s = self.exempt
        r = self.req(s)
        del r["rail_id"]
        self.assertEqual(self.intake().submit(r, self.actor(s))["reason"], "missing_fields")

    def test_rails_file_is_proposal_only(self):
        self.assertEqual(RAILS["status"], "proposal_offline_only_not_deployed")
        base = next(r for r in RAILS["rails"] if r["rail_id"] == "base-mainnet:USDC")
        self.assertIs(base["enabled"], False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
