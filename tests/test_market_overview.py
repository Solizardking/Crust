import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from studio import market_overview as m

NOW=1798678809
BASE={'schema':'crust/stack-status/v1','read_only':True,'as_of':NOW}
MARKET=BASE|{'market':{'network':'devnet','observed_at':NOW,'state':'open','price_in_force':{'value':'61470000','decimals':6},'price_age_seconds':7,'price_age_limit_seconds':30,'source':{'name':'Chainlink SOL/USD'},'context_slot':'538937041'},'windows':{'1h':{'scheduled':2,'sampled':2,'open':1,'refused':1,'unknown':0,'stale':0,'missing':0}}}
VENUE=BASE|{'venue':{'venue':'Imperial','affiliated':False,'used_by_our_market':False,'status':'live','observed_at':NOW,'market':{'book_at':NOW,'mid':'61.51','mark':'61.5','index':'61.5','spread_bps':'0.81','funding_percent_per_hour':'-0.01','halted':False}}}
POOL={'network':'devnet','program':'test-program','pool':'test-pool','slot':123,'tokens':{'tSOL':{'reserve':'100'},'tUSD':{'reserve':'6000'}},'price':{'tUSD_per_tSOL':'60'}}
class Markets(unittest.TestCase):
 def run_case(self,market=MARKET,venue=VENUE,pool=POOL,genesis=m.amm_tools.DEVNET):
  return m.build(lambda u:copy.deepcopy(market if u==m.MARKET else venue),lambda _:copy.deepcopy(pool),NOW,lambda:genesis)['markets']
 def test_all_cards_and_scope(self):
  x=self.run_case();self.assertEqual(x['percolator']['status'],'open');self.assertEqual(x['external_perps']['status'],'observed');self.assertEqual(x['amm']['status'],'rpc_observed');self.assertTrue(x['external_perps']['comparison_only']);self.assertTrue(x['amm']['test_only']);self.assertFalse(x['percolator']['mainnet_ready'])
 def test_oracle_stale_future_refused(self):
  for change in ({'observed_at':NOW-31},{'observed_at':NOW+1},{'state':'refused'},{'price_age_seconds':31},{'price_age_limit_seconds':60},{'network':'mainnet'}):
   v=copy.deepcopy(MARKET);v['market'].update(change);self.assertIsNone(self.run_case(market=v)['percolator']['price'])
 def test_venue_wrong_scope_or_stale(self):
  for change in ({'observed_at':NOW-31},{'used_by_our_market':True},{'affiliated':True}):
   v=copy.deepcopy(VENUE);v['venue'].update(change);self.assertIsNone(self.run_case(venue=v)['external_perps']['market'])
 def test_genesis_and_malformed(self):
  self.assertIsNone(self.run_case(genesis='wrong')['amm']['reserves']);self.assertIsNone(self.run_case(pool={})['amm']['reserves']);self.assertIsNone(self.run_case(market={})['percolator']['price'])
 def test_cache_guard_crosses_limit(self):
  result=m.build(lambda u:copy.deepcopy(MARKET if u==m.MARKET else VENUE),lambda _:copy.deepcopy(POOL),NOW,lambda:m.amm_tools.DEVNET)
  with patch.object(m,'_CACHE',result),patch.object(m,'_CACHE_AT',1),patch.object(m.time,'monotonic',return_value=2),patch.object(m.time,'time',return_value=NOW+25):self.assertIsNone(m.status()['markets']['percolator']['price'])
 def test_no_caller_url(self):
  with self.assertRaises(ValueError):m._fetch('https://example.com')
if __name__=='__main__':unittest.main()
