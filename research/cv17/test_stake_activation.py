import json
from pathlib import Path
import random
import unittest
from research.cv17 import stake_activation as s


class StakeActivationTests(unittest.TestCase):
    def test_bootstrap_and_epoch_boundaries(self):
        for n in (0,1,100,s.MAX):
            self.assertEqual(s.activation(n,s.MAX,s.MAX,0),dict(effective=n,activating=0,deactivating=0))
            self.assertEqual(s.activation(n,5,10,4),dict(effective=0,activating=0,deactivating=0))
            self.assertEqual(s.activation(n,5,10,5),dict(effective=0,activating=n,deactivating=0))
            self.assertEqual(s.activation(n,5,5,5),dict(effective=0,activating=0,deactivating=0))
            self.assertEqual(s.activation(n,s.MAX,10,10),dict(effective=n,activating=0,deactivating=n))

    def test_unknown_and_malformed(self):
        for args in ((100,5,10,6),(100,5,10,11),(100,s.MAX,10,11)):
            with self.assertRaises(s.NeedsHistory):
                s.activation(*args)
        for val in (-1,s.MAX+1,True,1.5):
            with self.assertRaises(ValueError):s.activation(val,0,10,0)

    def test_randomized_conservative_invariants(self):
        rng=random.Random(42)
        for _ in range(1000):
            n=rng.randrange(s.MAX+1)
            epoch=rng.randrange(100000)
            for a,d,t in ((s.MAX,s.MAX,epoch),(epoch+1,s.MAX,epoch),(epoch,s.MAX,epoch),(epoch,epoch,epoch),(s.MAX,epoch,epoch)):
                got=s.activation(n,a,d,t)
                self.assertLessEqual(got["effective"]+got["activating"],n)
                self.assertLessEqual(got["deactivating"],got["effective"])

    def test_local_actual_snapshot_weight(self):
        r=s.receipt()
        self.assertEqual(r,json.loads(Path(s.__file__).with_name("stake-activation-receipt.json").read_text()))
        for snap in r["snapshots"]:
            self.assertEqual(snap["epoch"],0)
            self.assertEqual(list(snap["represented_effective_by_vote"].values()),[999999997717120])
            self.assertEqual(snap["rows"][0]["status"],dict(effective=999999997717120,activating=0,deactivating=0))
        for key in ("source_reference_executed","full_epoch_history_supported","stake_set_authenticated","fork_choice","voting"):
            self.assertFalse(r[key])
