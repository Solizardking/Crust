"""Candidate-only local regressions. Never substitute the historical ELF."""
import hashlib
import os
from pathlib import Path
import unittest

import test_pool

HISTORICAL = "7553956ddc93d4280e35f20d1c60c5b5e6b8b48e6ea35a3355bc9605ae02ab23"


class CandidateGuards(unittest.TestCase):
    def setUp(self):
        path = os.environ.get("CRUST_POOL_CANDIDATE_ELF")
        if not path or hashlib.sha256(Path(path).read_bytes()).hexdigest() == HISTORICAL:
            self.skipTest("requires independently rebuilt candidate ELF; historical artifact is not the fix")
        # Reuse local fixtures, not the inherited test suite.
        self.fixture = test_pool.Attacks()
        self.fixture.setUp()

    def test_user_destination_not_pool_vault(self):
        f = self.fixture
        a = f.a.pubkey()
        for instruction, changes in [
            (f.pool.swap(a, 1_000, 1, True), {5: f.pool.vault_y}),
            (f.pool.swap(a, 1_000, 1, False), {5: f.pool.vault_x}),
            (f.pool.remove(a, 10_000, 1, 1), {5: f.pool.vault_x}),
            (f.pool.remove(a, 10_000, 1, 1), {6: f.pool.vault_y}),
        ]:
            f.refused(f.a, f.swapped(instruction, changes), test_pool.ACCOUNT)

    def test_user_accounts_must_be_disjoint(self):
        f = self.fixture
        a = f.a.pubkey()
        for instruction, changes in [
            (f.pool.swap(a, 1_000, 1, True), {4: f.pool.vault_x}),
            (f.pool.add(a, 1_000, 5_000), {5: f.pool.vault_x}),
            (f.pool.add(a, 1_000, 5_000), {6: f.pool.vault_y}),
        ]:
            f.refused(f.a, f.swapped(instruction, changes), ACCOUNT)
