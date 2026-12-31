"""Read-only market cards for Crust's dashboard agents. No wallet or write paths."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import copy
import json
import re
import threading
import time
import urllib.request

from studio import amm_tools
from studio.benchmark_status import NoRedirect

BASE = 'https://crust-stack-status-production.up.railway.app/api/stack/'
MARKET = BASE + 'status'
VENUE = BASE + 'venues/imperial'
TTL = 15
MAX_AGE = 30
_LIMIT = 512000
_LOCK = threading.Lock()
_CACHE = None
_CACHE_AT = 0.0
DECIMAL = re.compile(r'^-?\d{1,30}(?:\.\d{1,18})?$')


def _number(v, nonnegative=True):
    return v if isinstance(v, str) and DECIMAL.fullmatch(v) and (not nonnegative or not v.startswith('-')) else None


def _iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace('+00:00','Z')


def _fresh(t, now):
    return type(t) is int and 0 <= now - t <= MAX_AGE


def _fetch(url):
    if url not in (MARKET, VENUE):
        raise ValueError('unapproved URL')
    req = urllib.request.Request(url, headers={'Accept':'application/json','User-Agent':'crust-market-overview'})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=4) as response:
        raw=response.read(_LIMIT+1)
    if len(raw)>_LIMIT:
        raise ValueError('oversize')
    return json.loads(raw)


def _upstream(url, getter, now):
    d=getter(url)
    if d.get('schema')!='crust/stack-status/v1' or d.get('read_only') is not True or not _fresh(d.get('as_of'), now):
        raise ValueError('unavailable or stale')
    return d


def _oracle(getter, now):
    out={'status':'unknown','network':'devnet','test_only':True,'source':MARKET,'page':'https://percolator.crust.trade','price':None,'mainnet_ready':False}
    try:
        d=_upstream(MARKET,getter,now); m=d['market']; state=m.get('state')
        if m.get('network')!='devnet' or not _fresh(m.get('observed_at'),now) or state not in ('open','stale','refused'):
            return out
        p=m.get('price_in_force') or {}; age=m.get('price_age_seconds'); value=_number(p.get('value'))
        # Strict 30s guard also includes elapsed time since the service sample.
        effective_age=age+now-m['observed_at'] if type(age) is int and age>=0 else None
        valid=state=='open' and effective_age is not None and effective_age<=30 and m.get('price_age_limit_seconds')==30 and value is not None and type(p.get('decimals')) is int and 0<=p['decimals']<=18
        out.update(status=state if state!='open' or valid else 'stale',observed_at=_iso(m['observed_at']),price_age_seconds=effective_age,price_age_limit_seconds=30,
                   oracle_source=(m.get('source') or {}).get('name'),context_slot=m.get('context_slot'),program_readback=(d.get('deployment') or {}).get('status'))
        if valid:out['price']={'value':value,'decimals':p['decimals'],'scope':'Devnet test observation; not verified market truth'}
        w=(d.get('windows') or {}).get('1h') or {}
        if all(type(w.get(k)) is int and w[k]>=0 for k in ('scheduled','sampled','open','missing','refused','unknown','stale')) and w['sampled']+w['missing']==w['scheduled'] and sum(w[k] for k in ('open','refused','unknown','stale'))==w['sampled']:
            out['sampling_1h']={k:w[k] for k in ('scheduled','sampled','open','missing','refused','unknown','stale')}
    except Exception:
        pass
    return out


def _venue(getter, now):
    out={'status':'unknown','source':VENUE,'page':'https://crust.trade/perps','external_venue':'Imperial','comparison_only':True,'used_by_our_oracle':False,'market':None}
    try:
        v=_upstream(VENUE,getter,now)['venue']; m=v['market']
        if v.get('venue')!='Imperial' or v.get('affiliated') is not False or v.get('used_by_our_market') is not False or v.get('status')!='live' or not _fresh(v.get('observed_at'),now) or not _fresh(m.get('book_at'),now) or type(m.get('halted')) is not bool:
            return out
        vals={k:_number(m.get(k),k!='funding_percent_per_hour') for k in ('mid','mark','index','spread_bps','funding_percent_per_hour')}
        if any(x is None for x in vals.values()):return out
        out.update(status='halted' if m['halted'] else 'observed',observed_at=_iso(v['observed_at']),book_at=_iso(m['book_at']),market=vals,note='External public market data for comparison only; not a quote, oracle source or advice.')
    except Exception:
        pass
    return out


def _amm(reader, genesis):
    out={'status':'unknown','network':'devnet','test_only':True,'page':'https://amm.crust.trade','reserves':None,'mainnet_ready':False,'note':'RPC-reported pool state, unaudited test tokens only; not real SOL/USD.'}
    try:
        if genesis() != amm_tools.DEVNET:
            return out
        data=reader({}); tokens=data['tokens']
        if data.get('network')!='devnet' or type(data.get('slot')) is not int or data['slot']<0 or set(tokens)!= {'tSOL','tUSD'}:
            return out
        r={k:_number(tokens[k]['reserve']) for k in ('tSOL','tUSD')}
        if any(v is None for v in r.values()):return out
        out.update(status='rpc_observed',observed_at=_iso(time.time()),slot=data['slot'],reserves=r,program=data['program'],pool=data['pool'],test_price_tusd_per_tsol=_number(data['price']['tUSD_per_tSOL']))
    except Exception:
        pass
    return out


def build(getter=_fetch, reader=amm_tools.pool_state, now=None, genesis=lambda: amm_tools.rpc("getGenesisHash", [])):
    now=int(time.time()) if now is None else now
    with ThreadPoolExecutor(max_workers=3) as ex:
        f1=ex.submit(_oracle,getter,now);f2=ex.submit(_venue,getter,now);f3=ex.submit(_amm,reader,genesis)
        cards={'percolator':f1.result(),'external_perps':f2.result(),'amm':f3.result()}
    return {'schema':'crust/market-overview/v1','checked_at':_iso(now),'refresh_seconds':TTL,'read_only':True,'mainnet_ready':False,'markets':cards,
            'links':{'test_amm_quote_tool':'crust_amm_quote','percolator':'https://percolator.crust.trade','perps':'https://crust.trade/perps','amm':'https://amm.crust.trade'}}


def status():
    global _CACHE,_CACHE_AT
    # Single flight; no caller-selected URL, wallet or transactions.
    with _LOCK:
        if _CACHE is None or time.monotonic()-_CACHE_AT>=TTL:
            _CACHE=build();_CACHE_AT=time.monotonic()
        result=copy.deepcopy(_CACHE)
    # A cached source may cross the 30-second limit during the TTL.
    now=time.time()
    for key in ('percolator','external_perps'):
        row=result['markets'][key]; stamp=row.get('observed_at')
        if stamp:
            age=now-datetime.fromisoformat(stamp.replace('Z','+00:00')).timestamp()
            book_age=now-datetime.fromisoformat(row['book_at'].replace('Z','+00:00')).timestamp() if row.get('book_at') else age
            if max(age,book_age)>MAX_AGE or min(age,book_age)<0 or (key=='percolator' and row.get('price') and row.get('price_age_seconds',MAX_AGE)+max(0,now-datetime.fromisoformat(result['checked_at'].replace('Z','+00:00')).timestamp())>30):
                row['status']='unknown';row['price' if key=='percolator' else 'market']=None
    return result
