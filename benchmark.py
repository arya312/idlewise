"""Replay the same wall-clock offered load on four real local worker policies."""
import concurrent.futures
import json
import platform
import random
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
from idlewise.controller import Controller,POLICIES
from idlewise.model import ROOT

def run(seed=42):
    samples=json.loads((ROOT/"assets/heldout.json").read_text())
    rng=random.Random(seed)
    # Three short bursts separated by quiet periods. 24 requests, same schedule and examples.
    offsets=[round(base+i*.07+rng.uniform(0,.015),4) for base in (0.15,2.1,4.1) for i in range(8)]
    horizon=6.
    rows={}
    for policy in POLICIES:
        result=[]
        c=Controller(policy=policy,fixed_ttl=.75,min_ttl=.12,max_ttl=1.5,multiplier=3.,slo_ms=100.)
        t0=time.monotonic()
        def one(index,scheduled):
            sample=samples[index]
            began=time.monotonic()
            try:
                r=c.infer(sample["pixels"])
                return {"id":index,"scheduled_s":scheduled,"actual_send_s":began-t0,"expected":sample["expected"],"ok":True,**r}
            except Exception as e:return {"id":index,"scheduled_s":scheduled,"actual_send_s":began-t0,"ok":False,"error":type(e).__name__}
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                futures=[]
                for i,off in enumerate(offsets):
                    time.sleep(max(0,t0+off-time.monotonic()))
                    futures.append(ex.submit(one,i,off))
                result=[f.result() for f in futures]
            time.sleep(max(0,t0+horizon-time.monotonic()))
        finally:c.close()
        snap=c.snapshot()
        snap["accuracy_on_successes"]=sum(r["ok"] and r.get("label")==r.get("expected") for r in result)/max(1,sum(r["ok"] for r in result))
        rows[policy]={"summary":snap,"requests":result}
        print(policy,"requests",snap["successes"],"starts",snap["starts"],"active",round(snap["active_s"],3),"p95",round(snap["p95_ms"],3),flush=True)
    out={"schema":1,"date_utc":datetime.now(timezone.utc).isoformat(),
         "scope":"Real wall-clock local CPU subprocess scheduling. Toy digit model; no GPU, network, actual billing or extrapolated production savings.",
         "environment":{"platform":platform.platform(),"python":sys.version.split()[0],"machine":platform.machine()},
         "config":{"seed":seed,"horizon_s":horizon,"offsets_s":offsets,"fixed_ttl":.75,"min_ttl":.12,"max_ttl":1.5,"multiplier":3.,"slo_ms":100.,"assumed_rate_usd_per_hour":.6},"policies":rows}
    (ROOT/"results/benchmark.json").write_text(json.dumps(out,indent=2)+"\n")
    return out
if __name__=="__main__":run()
