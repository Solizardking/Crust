"""Measure only standalone Nano on the frozen local screenshot fixture.
Linux wait4 returns per-child CPU and peak RSS (KiB); no Chromium comparison.
"""
import hashlib,json,os,pathlib,platform,statistics,subprocess,tempfile,time
root=pathlib.Path(__file__).resolve().parent
binary=root/"nano"
with tempfile.TemporaryDirectory(dir=root) as d:
    output=pathlib.Path(d)/"out.png"
    results=[]; hashes=set(); snapshots=set()
    for _ in range(21):
        t=time.perf_counter_ns()
        with open(pathlib.Path(d)/"snap.json","wb") as snap:
            p=subprocess.Popen([binary,root/"fixture.html",output],stdout=snap)
            _,status,r=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status)
        if p.returncode:raise RuntimeError(p.returncode)
        results.append({"wall_ms":(time.perf_counter_ns()-t)/1e6,"cpu_ms":1000*(r.ru_utime+r.ru_stime),"rss_kib":r.ru_maxrss})
        hashes.add(hashlib.sha256(output.read_bytes()).hexdigest())
        snapshots.add(hashlib.sha256((pathlib.Path(d)/"snap.json").read_bytes()).hexdigest())
    assert len(hashes)==len(snapshots)==1
    print(json.dumps({"profile":"offline-single-fixture-render","platform":platform.platform(),"cpu_count":os.cpu_count(),"binary_bytes":binary.stat().st_size,"binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),"runs":len(results),"median":{k:statistics.median(x[k] for x in results) for k in results[0]},"max_rss_kib":max(x["rss_kib"] for x in results),"png_sha256":hashes.pop(),"snapshot_sha256":snapshots.pop(),"samples":results,"chromium_comparison":None},indent=2))
