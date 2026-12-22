# Repeated workload study

The original v0.1.0 release records one short burst trace. This follow-up suite broadens the question to different offered-load regimes rather than assuming the initial result generalizes.

## Reproduce

```sh
python -m unittest discover -s tests -v
python benchmark_suite.py --repetitions 3
```

The script uses three deliberately short synthetic request traces on a 2.8-second horizon: bursty (12 requests in 3 bursts), steady (12 evenly spaced requests with jitter), and sparse (4 requests separated by longer gaps). Seeds 100–102 determine jitter and held-out samples; each seed/pattern pair receives exactly the same schedule and input rows across all four policies. Policy order is shuffled deterministically between trace groups and cases run sequentially. No provider calls, costs or GPU use. The always-on process startup is counted in active time before the offered trace starts. The last request can be close to the horizon; closing the controller ends the experiment even if an idle timer would otherwise continue.

Aggregate results report the median, minimum and maximum of three individual repetitions for each policy/workload combination. The p95 statistic shown is the median of each trial's request p95, not the pooled p95. Four requests in a sparse replay are too few for a reliable tail percentile. Short durations and a toy classifier are intentionally low-cost and limit applicability. There is no confidence interval or production billing model. All sampled inputs and errors (if any) are retained. The raw file includes metrics and event logs and is compressed for storage.

To inspect the archived raw data:

```sh
python -c 'import gzip,json; d=json.load(gzip.open("results/suite.json.gz","rt")); print(json.dumps(d["aggregate"],indent=2))'
```

See [summary log](../results/suite-summary.log), [aggregate JSON](../results/suite-aggregate.json), [full raw JSON (gzip)](../results/suite.json.gz), and [test log](../results/suite-tests.log).
