"""M33 Proof Passport unit, semantic, and mutation tests."""
import copy
import json
from pathlib import Path
import unittest

from passport import (
    SCHEMA,
    build_passport,
    compute_digest,
    validate_passport,
)

M27_ELF_SHA = "0b123066e78e9bc96b55b10f48e9da6dd2357c8f0a01346309e509ca07698e63"
M30_POLICY_SHA = "a" * 64


def sample_devnet_oracle_passport():
    return build_passport(
        kind="oracle_observation",
        status="reference_only",
        cluster="devnet",
        program_id="65Rem2L4QbPGGZQMw1BYeBYZ4JS9t2P9btsnQq7zwXHC",
        program_elf_sha256=M27_ELF_SHA,
        abi_version="percolator-m27-v3",
        market_id="2TrkqjTDqkVNbaCiBrh1AfAqYq5mKG3VuonJnVofBuAj",
        source_identities=[
            {
                "provider": "chainlink-devnet",
                "store": "HEvSKofvBgfaexv23kMabbYqxasxU3mQ4ibBMEmJWHny",
                "feed": "99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR",
                "confidence_available": False,
                "upgrade_authority_third_party": True,
            }
        ],
        policy_id="crust/m30-source-policy/v1",
        policy_sha256=M30_POLICY_SHA,
        require_confidence=True,
        slot=538_884_985,
        commitment="finalized",
        timestamp_utc="2026-12-31T02:48:00Z",
        payload={"freshness_cap_secs": 30, "sampled_open": True, "ui_badge": "REFERENCE_ONLY"},
        checked_claims=["devnet_program_dump_matches_m27_elf_sha256", "freshness_30s_enforced"],
        evidence_limits=[
            "chainlink_devnet_confidence_unavailable",
            "single_source_not_multi_provider_quorum",
            "sampled_round_open_is_not_continuous_uptime",
        ],
        evidence_links=["research/percolator-oracle/m28/SHA256SUMS", "research/percolator-oracle/m30/SourcePolicy.lean"],
    )


def sample_m31_transition_passport():
    return build_passport(
        kind="market_transition",
        status="verified_scoped",
        cluster="localnet",
        program_id="5oEzAP4izB65uRm2yDAEf9oALGwHpWkDfyKb8zBY3euC",
        program_elf_sha256=M27_ELF_SHA,
        abi_version="percolator-m27-v3",
        market_id="localnet-litesvm-m31-fixture",
        source_identities=[
            {
                "provider": "local-litesvm-fixture",
                "store": "local-receiver",
                "feed": "local-sol-usd",
                "confidence_available": True,
                "upgrade_authority_third_party": False,
            }
        ],
        policy_id="crust/m31-risk-conservation/v1",
        policy_sha256="b" * 64,
        require_confidence=True,
        slot=141,
        commitment="local-litesvm",
        timestamp_utc="2026-12-31T02:58:00Z",
        payload={
            "steps_executed": 65,
            "total_tokens_conserved": True,
            "pnl_transferred": 17_847_930,
            "final_accounts_sha256": "9117cd30a7e811a3a6ca23ca96551c0f87d7b849ce6f69451d38efb27487c8d3",
        },
        checked_claims=[
            "exact_m27_elf_litesvm_replay",
            "spl_token_conservation_2000000000",
            "stale_31s_zero_state_diff",
            "lean_4_36_0_conservation_7_theorems",
        ],
        evidence_limits=[
            "local_synthetic_tokens_only",
            "two_party_lifecycle_not_full_multi_party_adl",
            "mainnet_no_go",
        ],
        evidence_links=["research/percolator-oracle/m31/lifecycle_replay.py", "research/percolator-oracle/m31/RiskConservation.lean"],
    )


class M33ProofPassportTests(unittest.TestCase):
    def test_valid_oracle_and_transition_passports_deterministic(self):
        p1 = sample_devnet_oracle_passport()
        p2 = sample_devnet_oracle_passport()
        self.assertEqual(p1["schema"], SCHEMA)
        self.assertEqual(p1["digest_sha256"], p2["digest_sha256"])
        self.assertTrue(validate_passport(p1))

        t1 = sample_m31_transition_passport()
        self.assertTrue(validate_passport(t1))

    def test_mutation_of_any_field_fails_validation(self):
        base = sample_devnet_oracle_passport()
        for field, mutated in (
            ("slot", base["slot"] + 1),
            ("program_elf_sha256", "0" * 64),
            ("status", "stale"),
            ("timestamp_utc", "2026-12-31T02:48:01Z"),
            ("payload", {**base["payload"], "sampled_open": False}),
            ("checked_claims", [*base["checked_claims"], "forged_claim"]),
        ):
            bad = copy.deepcopy(base)
            bad[field] = mutated
            with self.assertRaises(ValueError, msg=f"mutation of {field} should fail"):
                validate_passport(bad)

    def test_semantic_guards_block_dishonest_passports(self):
        # Cannot claim verified_scoped when confidence_available is False and require_confidence is True
        bad_conf = sample_devnet_oracle_passport()
        bad_conf["status"] = "verified_scoped"
        bad_conf["digest_sha256"] = compute_digest(bad_conf)
        with self.assertRaises(ValueError):
            validate_passport(bad_conf)

        # Cannot claim blanket certification
        bad_cert = sample_devnet_oracle_passport()
        bad_cert["is_blanket_certification"] = True
        bad_cert["digest_sha256"] = compute_digest(bad_cert)
        with self.assertRaises(ValueError):
            validate_passport(bad_cert)

        # Unknown schema version rejected
        bad_schema = sample_devnet_oracle_passport()
        bad_schema["schema"] = "crust/percolator-proof-passport/v99"
        bad_schema["digest_sha256"] = compute_digest(bad_schema)
        with self.assertRaises(ValueError):
            validate_passport(bad_schema)

        # Unauthorized mainnet live execution cluster rejected
        bad_cluster = sample_devnet_oracle_passport()
        bad_cluster["cluster"] = "mainnet"
        bad_cluster["digest_sha256"] = compute_digest(bad_cluster)
        with self.assertRaises(ValueError):
            validate_passport(bad_cluster)

    def test_sample_passports_json_matches_validator(self):
        sample_path = Path(__file__).resolve().parent / "sample-passports.json"
        if sample_path.is_file():
            items = json.loads(sample_path.read_text())
            self.assertGreaterEqual(len(items), 2)
            for item in items:
                self.assertTrue(validate_passport(item))


if __name__ == "__main__":
    unittest.main()
