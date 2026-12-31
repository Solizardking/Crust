from datetime import datetime, timezone
import copy
import unittest
from unittest.mock import patch
from studio import benchmark_status as b

NOW = datetime(2026, 12, 31, 1, tzinfo=timezone.utc)
SHA = 'a' * 40
RECEIPT = {'schema':'crust/bench-feed/v1','run':{'run_id':123,'run_number':5,'commit':SHA,'date':'2026-12-31T00:30:00Z'},'passed':True,'transactions':10,'shards':2,'load':{'draft-amm':{'transactions':10,'accepted':8,'rejected':2,'mismatches':0,'cu_max':100,'cu_mean':90}}}
RUN = {'workflow_runs':[{'id':123,'run_number':5,'head_sha':SHA,'head_branch':'main','path':'.github/workflows/benchmark-loop.yml','status':'completed','conclusion':'success','updated_at':'2026-12-31T00:31:00Z'}]}

class BenchmarkStatusTests(unittest.TestCase):
    def check(self, receipt=RECEIPT, run=RUN):
        return b.build_status(lambda url: copy.deepcopy(receipt if url == b.FEED else run), NOW)
    def test_current(self):
        x = self.check(); self.assertEqual(x['status'],'current'); self.assertEqual(x['latest_published_receipt']['wrong_results'],0)
    def test_failed_new_workflow(self):
        run=copy.deepcopy(RUN); run['workflow_runs'][0].update(id=124,run_number=6,conclusion='failure')
        x=self.check(run=run); self.assertEqual(x['status'],'stale'); self.assertEqual(x['latest_workflow']['run_number'],6); self.assertTrue(x['latest_published_receipt']['passed'])
    def test_new_success_unpublished(self):
        run=copy.deepcopy(RUN); run['workflow_runs'][0].update(id=124,run_number=6)
        self.assertEqual(self.check(run=run)['status'],'stale')
    def test_old_receipt(self):
        r=copy.deepcopy(RECEIPT);r['run']['date']='2026-12-23T00:30:00Z';self.assertEqual(self.check(receipt=r)['status'],'stale')
    def test_future_or_malformed(self):
        for key,value in [('transactions',11),('passed','true'),('schema','wrong')]:
            r=copy.deepcopy(RECEIPT);r[key]=value;self.assertEqual(self.check(receipt=r)['status'],'unavailable')
        r=copy.deepcopy(RECEIPT);r['run']['date']='2027-01-01T00:00:00Z';self.assertIsNone(self.check(receipt=r)['latest_published_receipt'])
    def test_wrong_branch_commit_or_failed_same_run(self):
        for key,value,expected in [('head_branch','other','unavailable'),('head_sha','b'*40,'stale'),('conclusion','failure','stale')]:
            r=copy.deepcopy(RUN);r['workflow_runs'][0][key]=value;self.assertEqual(self.check(run=r)['status'],expected)
    def test_failed_fetch(self):
        x=b.build_status(lambda url: (_ for _ in ()).throw(OSError()),NOW);self.assertEqual(x['status'],'unavailable');self.assertIsNone(x['latest_workflow']);self.assertIsNone(x['latest_published_receipt'])
    def test_no_caller_url(self):
        with self.assertRaises(ValueError): b.fetch('https://example.com')
    def test_cache_shared_and_copy(self):
        with patch.object(b,'_CACHE',None),patch.object(b,'_CACHE_AT',0),patch.object(b,'build_status',return_value={'status':'current'}) as f:
            x=b.status();x['status']='bad';self.assertEqual(b.status()['status'],'current');f.assert_called_once()

if __name__=='__main__':unittest.main()
