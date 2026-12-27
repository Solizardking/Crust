"""Offline synthetic single-head attention. No model, GPU, or agent tools."""
import numpy as np
import time, json, platform
from statistics import median
def softmax(x):
    v = np.exp(x - x.max(axis=-1,keepdims=True))
    return v / v.sum(axis=-1,keepdims=True)
def independent(q,k,v,ks,vs):
    return np.stack([softmax((np.concatenate((k,ks[i])) @ q[i])/np.sqrt(q.shape[-1])) @ np.concatenate((v,vs[i])) for i in range(len(q))])
def shared(q,k,v,ks,vs):
    scale=np.sqrt(q.shape[-1])
    prefix=(q @ k.T)/scale
    suffix=np.einsum('asd,ad->as',ks,q)/scale
    probabilities=softmax(np.concatenate((prefix,suffix),axis=-1))
    return probabilities[:,:len(k)] @ v + np.einsum('as,asd->ad',probabilities[:,len(k):],vs)
def bench():
    rows=[]
    rng=np.random.default_rng(878)
    for length in (1024,4096,16384):
      for agents in (1,2,4,8,16):
        d=64; suffix=32
        k,v=[rng.standard_normal((length,d),dtype=np.float32) for _ in range(2)]
        k.flags.writeable=v.flags.writeable=False
        ks,vs=[rng.standard_normal((agents,suffix,d),dtype=np.float32) for _ in range(2)]
        q=rng.standard_normal((agents,d),dtype=np.float32)
        a,b=independent(q,k,v,ks,vs),shared(q,k,v,ks,vs)
        err=float(np.max(np.abs(a-b)))
        np.testing.assert_allclose(a,b,rtol=1e-4,atol=2e-6)
        samples=[[],[]]
        for _ in range(9):
          for i,fn in enumerate((independent,shared)):
            t=time.perf_counter_ns();fn(q,k,v,ks,vs);samples[i].append((time.perf_counter_ns()-t)/1e6)
        rows.append(dict(prefix=length,agents=agents,head_dim=d,suffix=suffix,max_abs_error=err,independent_ms=median(samples[0]),shared_ms=median(samples[1]),duplicated_prefix_storage_bytes=agents*(k.nbytes+v.nbytes),shared_prefix_storage_bytes=k.nbytes+v.nbytes))
    print(json.dumps(dict(scope="synthetic CPU NumPy attention, one head, one decode step, no model/Metal/token generation",machine=platform.machine(),numpy=np.__version__,rows=rows),indent=2))
if __name__=='__main__': bench()
