# IdleWise

**An experimental, workload-aware inference worker lifecycle controller.** Start, reuse and release an isolated model worker using always-on, fixed idle, adaptive idle, and per-request policies. This is a standalone project, independent of CLA and Nuef.

[**Try the live browser demo**](https://arya312.github.io/idlewise/demo/) · [Test logs](results/tests.log) · [GitHub Actions](https://github.com/arya312/idlewise/actions) · [Raw benchmark data](results/benchmark.json) · [Architecture](docs/architecture.md)

> **Scope:** Real CPU process lifecycle and real browser inference, not a deployed decentralized GPU service. The price field is hypothetical, not measured charges. AI-assisted implementation and drafting; intended for review and independent reproduction. No employer code or records are used. No sponsor, employer or institution endorsement is implied.

## Why build it?

For irregular model-serving traffic, keeping a worker ready can minimize latency but also occupy resources during idle periods. Releasing it quickly can reduce the time resources are held, but requests must pay for startup. Existing serving systems already offer scaling to zero; IdleWise is a small, inspectable experiment for measuring lifecycle trade-offs. Its proposed next stage is to test the policy against actual decentralized compute allocation and billing.

## Run it locally (Python 3.12+; no dependencies for runtime)

Clone the repository, open its root directory, and run:

```sh
python -m unittest discover -s tests -v
python -m idlewise.api --policy adaptive --port 8000
```

In another terminal send a **real** model request using a held-out example:

```sh
python - <<'PY'
import json, urllib.request
sample=json.load(open("assets/heldout.json"))[0]
body=json.dumps({"pixels":sample["pixels"]}).encode()
req=urllib.request.Request("http://127.0.0.1:8000/predict",data=body,headers={"Content-Type":"application/json"})
print("Expected:",sample["expected"])
print(json.load(urllib.request.urlopen(req)))
print(json.load(urllib.request.urlopen("http://127.0.0.1:8000/metrics")))
PY
```

`/predict` returns the predicted digit, cold/warm flag, startup/queue/compute/total latency and chosen idle timeout. `/metrics` exposes successes, failures, process starts/stops, uptime, p95, SLO misses and recent events. The API listens only on loopback by default and is **not hardened for public network access**. Stop it with Ctrl-C. Dockerfile supplied (not yet tested in Docker); local-only mapping: `docker run --rm -p 127.0.0.1:8000:8000 idlewise`.

For the browser demo, run `python -m http.server 8080`, then visit `http://localhost:8080/demo/`. The browser creates and terminates real Web Workers and classifies held-out digits locally; it is not connected to the Python API or a paid GPU. The browser and Python run separate experiments.

## Reproduce the wall-clock experiment

```sh
python benchmark.py
```

The same scheduled 24-request offered trace (three eight-request bursts, synthetic arrivals, 6 s horizon) and the same toy model/classification inputs are replayed across four policies. All process lifecycles and predictions actually execute locally. In the always-on case, startup occurs before the offered traffic but is counted in recorded uptime. Each policy independently receives the same request schedule; browser timing is separate.

| Policy | Successful | Starts | Process uptime (s) | Request p95 (ms) | 100 ms SLO misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Always on | 24/24 | 1 | 6.078 | 1.09 | 0 |
| Fixed, 0.75 s | 24/24 | 3 | 3.723 | 43.55 | 0 |
| Adaptive | 24/24 | 3 | 2.390 | 46.90 | 0 |
| Per request | 24/24 | 24 | 1.374 | 84.98 | 0 |

Recorded on one machine with Python 3.12. The adaptive policy reduced **measured child-process uptime** by 60.7% relative to always-on in this short test, trading tail latency for resource release. Per-request uses even less uptime in this configuration and has substantially higher p95. These are not GPU, LLM, provider or production cost savings. All four policies correctly predicted the same 23/24 samples; the trained toy model has 433/450 accuracy on held-out rows (96.22%). Raw events, request rows, assumptions and timing are in [results/benchmark.json](results/benchmark.json). Tests: [results/tests.log](results/tests.log) (13 passed locally). CI runs on push and pull request.

## Follow-up benchmark: repeated workload traces

A later main-branch experiment repeats three traffic patterns across three seeds per process policy (36 sequential trials, 336 offered requests, all completed). All 16 local unit/integration tests passed. This is separate from the initial v0.1.0 tagged run.

| Traffic | Always uptime (s) | Fixed uptime (s) | Adaptive uptime (s) | Per-request uptime (s) | Adaptive p95 (ms) | Adaptive SLO misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| bursty | 2.921 | 2.509 | 1.231 | 0.620 | 54.69 | 0 |
| steady | 2.849 | 2.696 | 2.698 | 0.574 | 24.33 | 0 |
| sparse | 2.845 | 2.617 | 2.702 | 0.363 | 89.24 | 2 |

Each uptime and p95 cell is the median of three trials; misses are totals. Adaptive process uptime reduction relative to always-on was **57.87% for bursty**, **5.29% for steady**, and **5.00% for sparse**. This version of the adaptive heuristic is not universally superior: in sparse traffic it held the worker almost as long as always-on and had 2 misses. Per-request policy reduced uptime further but missed the illustrative 100 ms target on 19 requests across the three regimes. This supports selecting a policy by workload and latency constraint, not claiming a universal reduction.

See [reproduction protocol](docs/benchmark-suite.md), [aggregate JSON](results/suite-aggregate.json), [full compressed raw results](results/suite.json.gz), and [16-test log](results/suite-tests.log).

## Model and provenance

Runtime uses only Python's standard library and a serialized multiclass linear model. To regenerate the model and samples:
```sh
pip install -r requirements-train.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python train.py
```
See [dataset attribution](assets/ATTRIBUTION.md) and [model card](assets/model_card.json). Software code is MIT licensed; the dataset-derived held-out examples retain CC BY 4.0 attribution. The dataset is scikit-learn's copy of the UCI optical digit recognition test subset, with a new stratified train/test split.

## Next steps

- Add a bounded, opt-in remote LLM inference adapter using an authorized endpoint.
- Measure actual provider job startup/stop, successful requests, token throughput, latency and bill differences under granted credits. See [protocol](docs/nosana-experiment.md).
- Extend the follow-up workload suite to longer traces, stronger baselines, actual GPU hardware, failures and charging constraints.
- Obtain independent reproduction and feedback from MLOps/SRE practitioners.

Do not treat a modeled price, process uptime, or public repository as proof of GPU use or paid adoption. No paid jobs have been launched by this project.
