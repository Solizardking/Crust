import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from native import agave_replay as replay


class Visibility(unittest.TestCase):
    @patch.object(replay.time, "sleep")
    @patch.object(replay, "rpc")
    def test_wait_for_later_bank(self, rpc, sleep):
        rpc.side_effect = [{"context": {"slot": s}, "value": {"blockhash": str(s)}}
                           for s in [0, 5, 6]]
        self.assertEqual(replay.ready_blockhash(18899, 5), (6, "6"))
        self.assertEqual(sleep.call_count, 2)
        rpc.assert_called_with(18899, "getLatestBlockhash", {"commitment": "finalized"})

    @patch.object(replay, "rpc")
    def test_stalled_genesis(self, rpc):
        rpc.return_value = {"context": {"slot": 0}}
        with self.assertRaisesRegex(RuntimeError, "did not advance"):
            replay.ready_blockhash(18899, 0, timeout=0)

    @patch.object(replay, "rpc")
    def test_loader_failure_is_preserved(self, rpc):
        err = {"InstructionError": [0, "UnsupportedProgramId"]}
        rpc.return_value = {"context": {"slot": 2},
                            "value": {"err": err, "logs": ["Program is not deployed"]}}
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "validator.log"
            with self.assertRaisesRegex(RuntimeError, "UnsupportedProgramId"):
                replay.simulate(18899, "data", 1, 0, None, log)
            details = json.loads(log.with_suffix(".failure.json").read_text())
            self.assertEqual(details["logs"], ["Program is not deployed"])
        rpc.assert_called_once_with(18899, "simulateTransaction", "data",
                                    {"encoding": "base64", "sigVerify": False,
                                     "commitment": "finalized", "minContextSlot": 1})

    @patch.object(replay, "rpc")
    def test_expected_status_and_bank(self, rpc):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "validator.log"
            for expected in [None, {"InstructionError": [0, {"Custom": 1}]}]:
                rpc.return_value = {"context": {"slot": 2}, "value": {"err": expected}}
                replay.simulate(18899, "data", 2, 1, expected, log)
                with self.assertRaisesRegex(RuntimeError, "simulation mismatch"):
                    replay.simulate(18899, "data", 3, 1, expected, log)
