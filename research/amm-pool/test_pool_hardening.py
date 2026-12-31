"""Candidate-only local regressions. Never substitute the historical ELF."""
import hashlib
import os
from pathlib import Path
import unittest

import client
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

    def _snapshot(self):
        f = self.fixture
        return (
            f.world.kept(),
            f.world.vaults(),
            f.world.has(f.a),
            f.world.has(f.b),
            f.world.has(f.thief),
        )

    def test_user_destination_not_pool_vault(self):
        f = self.fixture
        a = f.a.pubkey()
        for instruction, changes in [
            (f.pool.swap(a, 1_000, 1, True), {5: f.pool.vault_y}),
            (f.pool.swap(a, 1_000, 1, False), {5: f.pool.vault_x}),
            (f.pool.remove(a, 10_000, 1, 1), {5: f.pool.vault_x}),
            (f.pool.remove(a, 10_000, 1, 1), {6: f.pool.vault_y}),
        ]:
            before = self._snapshot()
            f.refused(f.a, f.swapped(instruction, changes), test_pool.ACCOUNT)
            self.assertEqual(self._snapshot(), before)

    def test_user_accounts_must_be_disjoint(self):
        f = self.fixture
        a = f.a.pubkey()
        for instruction, changes in [
            (f.pool.swap(a, 1_000, 1, True), {4: f.pool.vault_x}),
            (f.pool.add(a, 1_000, 5_000), {5: f.pool.vault_x}),
            (f.pool.add(a, 1_000, 5_000), {6: f.pool.vault_y}),
        ]:
            before = self._snapshot()
            f.refused(f.a, f.swapped(instruction, changes), test_pool.ACCOUNT)
            self.assertEqual(self._snapshot(), before)

    def test_wrong_owner_and_mint_rejected_with_zero_delta(self):
        f = self.fixture
        a = f.a.pubkey()
        b = f.b.pubkey()
        b_x = client.wallet_account(b, f.pool.x)
        a_y = client.wallet_account(a, f.pool.y)
        for instruction, changes in [
            # Wrong owner on source token account
            (f.pool.swap(a, 1_000, 1, True), {4: b_x}),
            # Wrong mint on source token account (y passed where x expected)
            (f.pool.swap(a, 1_000, 1, True), {4: a_y}),
            # Wrong owner on add source
            (f.pool.add(a, 1_000, 5_000), {5: b_x}),
            # Wrong owner on remove destination
            (f.pool.remove(a, 10_000, 1, 1), {5: b_x}),
        ]:
            before = self._snapshot()
            f.refused(f.a, f.swapped(instruction, changes), test_pool.ACCOUNT)
            self.assertEqual(self._snapshot(), before)

    def test_refused_swap_and_remove_preserve_all_balances(self):
        f = self.fixture
        a = f.a.pubkey()
        for instruction, code in [
            (f.pool.swap(a, 1_000, 10**12, True), test_pool.LIMIT),
            (f.pool.swap(a, 0, 0, True), test_pool.AMOUNT),
            (f.pool.remove(a, 10_000, 10**12, 1), test_pool.LIMIT),
            (f.pool.remove(a, 0, 0, 0), test_pool.AMOUNT),
        ]:
            before = self._snapshot()
            f.refused(f.a, instruction, code)
            self.assertEqual(self._snapshot(), before)


class NonTestBuildGuards(unittest.TestCase):
    def setUp(self):
        self.nontest = os.environ.get("CRUST_POOL_NONTEST_ELF")
        if not self.nontest or hashlib.sha256(Path(self.nontest).read_bytes()).hexdigest() == HISTORICAL:
            self.skipTest("requires independently rebuilt non-test candidate ELF (CRUST_POOL_NONTEST_ELF)")

    def test_non_test_candidate_excludes_faucet(self):
        prev = os.environ.get("CRUST_POOL_CANDIDATE_ELF")
        os.environ["CRUST_POOL_CANDIDATE_ELF"] = self.nontest
        try:
            world = test_pool.World().open()
            thief = world.thief.pubkey()
            before_thief = world.has(world.thief)
            got = world.send(world.thief, client.test_tokens(test_pool.PROGRAM, thief, world.pool.x))
            self.assertEqual(got, "InstructionErrorFieldless.InvalidInstructionData")
            self.assertEqual(world.has(world.thief), before_thief)
        finally:
            if prev is None:
                os.environ.pop("CRUST_POOL_CANDIDATE_ELF", None)
            else:
                os.environ["CRUST_POOL_CANDIDATE_ELF"] = prev
