# IdleWise worker lifecycle benchmark replication

Manuscript: Benchmark the Decision, Not Just the Worker: Evaluating Resource Lifecycles Under Changing Workloads.

Source revision: https://github.com/arya312/idlewise/tree/31538bd8a7aab786f15437753c9dc45ac2a4b0e2
Original archive: results/suite.json.gz, suite-aggregate.json, suite-tests.log. The files are unchanged from that revision.
Supplement: review_replay.py, review-original-audit.json, review-fresh-suite.json.gz, review-fresh-aggregate.json, review-fresh-audit.json and review-run.log.

## Run
From the extracted folder, with Python 3.12+:
```
python review_replay.py
```
The replay uses unchanged benchmark_suite.py, idlewise/controller.py, model.py, worker.py and the provided model and held-out assets. No cloud credentials, GPU, external network, or third-party packages are required for this suite. The script rechecks original traces, counts and p95s, verifies aggregate equality and runs new cases with seeds 200–202. It overwrites the review output files; retain a copy of the included records for comparison.

The original and fresh suites each contain 36 sequential trials and 336 offered requests. Each paired policy sees the same offered trace and input sample indices. All requests completed in these two suites. The 100 ms full offered-denominator metric counts unsuccessful and slow requests once each; the original controller counter counts slow successes only. Timing varies with local host scheduling, so the results will not be bit-identical. The original and replay report Linux 6.18.64 x86_64 and Python 3.12.16. The replay is not an independently operated or cross-host replication. See docs/benchmark-suite.md for the original protocol. These supplemental results are publicly available in this directory. The complete, self-contained ZIP below preserves the original review archive verbatim.

## Scope
Toy CPU classifier, not production performance, a GPU experiment, cloud billing, or an optimality proof. The included data/model attribution and source license are retained. The browser demo is not part of the recorded benchmark.

## Downloads and recorded evidence

- [Complete reproducibility archive](IdleWise_Worker_Lifecycle_Review_Replication.zip) — includes the pinned source, model assets, original and new raw results, scripts and attribution.
- [SHA-256 checksums](SHA256SUMS.txt)
- [Fresh raw records](results/review-fresh-suite.json.gz)
- [Fresh aggregate results](results/review-fresh-aggregate.json)
- [Fresh audit](results/review-fresh-audit.json)
- [Original audit](results/review-original-audit.json)
- [Run log](results/review-run.log)
- [Replay script](review_replay.py) — run with the extracted archive as the working directory.

The original 36 trials and the supplemental 36 trials are distinct; this repository supplements the earlier experiment without changing its archived results.
