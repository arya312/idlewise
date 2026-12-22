"""Repeatable local CPU benchmark across bursty, steady and sparse request traces.

No network operations. Run `python benchmark_suite.py --repetitions 3`.
The measured unit is process-active wall-clock seconds, not metered billing.
"""
from __future__ import annotations
import argparse
import concurrent.futures
from datetime import datetime, timezone
import json
import platform
import random
import statistics
import sys
import time
from pathlib import Path

from idlewise.controller import Controller, POLICIES
from idlewise.model import ROOT

HORIZON = 2.8
PATTERNS = ('bursty', 'steady', 'sparse')
CONFIG = dict(fixed_ttl=.75, min_ttl=.12, max_ttl=1.5, multiplier=3., slo_ms=100.)


def make_trace(pattern, seed, n_samples):
    rng = random.Random(seed)
    if pattern == 'bursty':
        base = [b + i * .035 for b in (.10, 1.02, 2.00) for i in range(4)]
    elif pattern == 'steady':
        base = [.10 + i * .21 for i in range(12)]
    elif pattern == 'sparse':
        base = [.10, .95, 1.80, 2.65]
    else:
        raise ValueError('unknown workload')
    return [(round(t + rng.uniform(0, .008), 4), index) for t, index in
            zip(base, rng.sample(range(n_samples), len(base)))]


def run_case(pattern, seed, policy, samples):
    trace = make_trace(pattern, seed, len(samples))
    results = []
    c = Controller(policy=policy, **CONFIG)
    t0 = time.monotonic()
    def one(offset, index):
        sample = samples[index]
        sent = time.monotonic() - t0
        try:
            payload = c.infer(sample['pixels'])
            return dict(offset_s=offset, sent_s=sent, sample_index=index,
                        expected=sample['expected'], ok=True, **payload)
        except Exception as exc:
            return dict(offset_s=offset, sent_s=sent, sample_index=index,
                        expected=sample['expected'], ok=False, error=type(exc).__name__)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = []
            for offset, index in trace:
                time.sleep(max(0., t0 + offset - time.monotonic()))
                futures.append(pool.submit(one, offset, index))
            results = [f.result() for f in futures]
        time.sleep(max(0., t0 + HORIZON - time.monotonic()))
    finally:
        c.close()
    snapshot = c.snapshot()
    snapshot['correct'] = sum(r['ok'] and r.get('label') == r['expected'] for r in results)
    return dict(pattern=pattern, seed=seed, policy=policy, trace=trace,
                elapsed_s=time.monotonic()-t0, metrics=snapshot, requests=results)


def summarize(cases):
    output = {}
    for pattern in PATTERNS:
        output[pattern] = {}
        for policy in POLICIES:
            metrics = [c['metrics'] for c in cases if c['pattern'] == pattern and c['policy'] == policy]
            if not metrics:
                continue
            def stats(key):
                vals = [m[key] for m in metrics if m[key] is not None]
                return dict(median=statistics.median(vals), minimum=min(vals), maximum=max(vals)) if vals else None
            output[pattern][policy] = dict(replicates=len(metrics),
                offered=sum(m['requests'] for m in metrics), successes=sum(m['successes'] for m in metrics),
                correct=sum(m['correct'] for m in metrics), errors=sum(m['errors'] for m in metrics),
                slo_misses=sum(m['slo_misses'] for m in metrics),
                active_s=stats('active_s'), p95_ms=stats('p95_ms'), starts=stats('starts'))
    return output


def main(repetitions=3, output=ROOT/'results/suite.json'):
    if repetitions < 1 or repetitions > 20:
        raise ValueError('repetitions must be 1–20')
    samples = json.loads((ROOT/'assets/heldout.json').read_text())
    cases = []
    # Sequential execution avoids intentionally contending policies; shuffle order
    # per trace to reduce systematic order effects from the host's load.
    for repetition in range(repetitions):
        for pattern in PATTERNS:
            seed = 100 + repetition
            policies = list(POLICIES)
            random.Random(f'{pattern}:{seed}').shuffle(policies)
            for policy in policies:
                case = run_case(pattern, seed, policy, samples)
                cases.append(case)
                m = case['metrics']
                print(f'{pattern:7} {seed} {policy:11} {m["successes"]}/{m["requests"]} active={m["active_s"]:.3f}s p95={m["p95_ms"]:.2f}ms', flush=True)
    result = dict(schema=1, date_utc=datetime.now(timezone.utc).isoformat(),
                  scope='Local CPU subprocess lifecycle only; no GPU, provider or actual billed cost.',
                  environment=dict(platform=platform.platform(), python=sys.version.split()[0], machine=platform.machine()),
                  config=dict(horizon_s=HORIZON, repetitions=repetitions, seeds=list(range(100,100+repetitions)), **CONFIG),
                  aggregate=summarize(cases), cases=cases)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2)+'\n')
    return result

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repetitions', type=int, default=3)
    p.add_argument('--output', type=Path, default=ROOT/'results/suite.json')
    args = p.parse_args()
    main(args.repetitions, args.output)
