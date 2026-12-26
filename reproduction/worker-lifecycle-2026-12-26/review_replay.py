"""Re-audit archived IdleWise records and rerun with three fresh seeds.
Run from the pinned repository root with Python 3.12+; no network or provider.
The original controller and trace generator are unchanged. Fresh cases use seeds 200–202.
"""
from collections import Counter
from pathlib import Path
import json, gzip, random, platform, sys, statistics, math
from datetime import datetime, timezone
from benchmark_suite import run_case, summarize, make_trace, PATTERNS, POLICIES, CONFIG, HORIZON
from idlewise.controller import quantile

def audit(data):
    cases=data["cases"]
    paired={}
    for case in cases:
        trace=case["trace"]; req=case["requests"]; m=case["metrics"]
        assert len(trace)==len(req)
        assert [(x["offset_s"],x["sample_index"]) for x in req]==[tuple(x) for x in trace]
        key=(case["pattern"],case["seed"])
        if key in paired: assert paired[key]==trace
        paired[key]=trace
        successful=[x for x in req if x["ok"]]
        full_misses=sum((not x["ok"]) or (x["latency_ms"]>data["config"]["slo_ms"]) for x in req)
        assert m["successes"]==len(successful)
        assert m["slo_misses"]==sum(x["latency_ms"]>data["config"]["slo_ms"] for x in successful)
        assert math.isclose(m["p95_ms"],quantile([x["latency_ms"] for x in successful],.95),rel_tol=1e-10)
        case["audit"]={"offered_from_schedule":len(trace),"completed":len(successful),"unsuccessful":len(trace)-len(successful),"full_target_misses":full_misses}
    audit_groups={}
    for pattern in PATTERNS:
        audit_groups[pattern]={}
        for policy in POLICIES:
            cs=sorted([x for x in cases if x["pattern"]==pattern and x["policy"]==policy],key=lambda x:x["seed"])
            audit_groups[pattern][policy]={
                "offered":sum(x["audit"]["offered_from_schedule"] for x in cs),
                "completed":sum(x["audit"]["completed"] for x in cs),
                "full_misses":sum(x["audit"]["full_target_misses"] for x in cs),
                "active_s":[x["metrics"]["active_s"] for x in cs],
                "trial_p95_ms":[x["metrics"]["p95_ms"] for x in cs],
                "seeds":[x["seed"] for x in cs]}
    return audit_groups

def main():
    original=json.load(gzip.open("results/suite.json.gz","rt"))
    orig=audit(original)
    assert summarize(original["cases"])==original["aggregate"]
    Path("results/review-original-audit.json").write_text(json.dumps(orig,indent=2)+"\n")
    print("ARCHIVE VERIFIED: 36 trials, same scheduled traces across each seed/pattern; recomputed aggregates agree.",flush=True)
    samples=json.loads(Path("assets/heldout.json").read_text())
    cases=[]
    for seed in (200,201,202):
        for pattern in PATTERNS:
            policies=list(POLICIES)
            random.Random(f"{pattern}:{seed}").shuffle(policies)
            for policy in policies:
                case=run_case(pattern,seed,policy,samples)
                cases.append(case)
                print(pattern,seed,policy,case["metrics"]["successes"],case["metrics"]["active_s"],case["metrics"]["p95_ms"],flush=True)
    result=dict(schema=1,scope="Supplemental local CPU subprocess repeat; no GPU/provider billing",date_utc=datetime.now(timezone.utc).isoformat(),environment=dict(platform=platform.platform(),python=sys.version.split()[0],machine=platform.machine()),config=dict(horizon_s=HORIZON,repetitions=3,seeds=[200,201,202],**CONFIG),aggregate=summarize(cases),cases=cases)
    audited=audit(result)
    with gzip.open("results/review-fresh-suite.json.gz","wt") as f:json.dump(result,f)
    Path("results/review-fresh-audit.json").write_text(json.dumps(audited,indent=2)+"\n")
    Path("results/review-fresh-aggregate.json").write_text(json.dumps(result["aggregate"],indent=2)+"\n")
    print("SUPPLEMENTAL RUN COMPLETE",json.dumps(result["environment"]),flush=True)
if __name__=="__main__": main()

