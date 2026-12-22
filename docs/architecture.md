# Architecture and scope

```mermaid
flowchart TD
    A[Local HTTP request /predict] --> B[Validate 64 normalized pixels]
    B --> C[Serialized controller lock]
    C --> D{Worker alive and unexpired?}
    D -->|No| E[Start isolated Python child]
    D -->|Yes| F[Reuse child]
    E --> G[Await readiness]
    F --> H[Send JSON through stdin]
    G --> H
    H --> I[Linear model prediction]
    I --> J[Measure queue, startup, compute and total latency]
    J --> K[Set idle timeout per selected policy]
    K --> L[Terminate when idle, or reuse before expiry]
    J --> M[Metrics and bounded event history]
```

The worker is a real Python child with no cloud access. Lifecycle decisions use elapsed wall time, not future traffic. Adaptive policy uses an exponential moving average of previously observed gaps: EMA = 0.75 × old + 0.25 × latest gap; ttl = clamp(3 × EMA, min, max). Default min/max for the benchmark are 0.12 s and 1.5 s. Each inference is serialized; the implementation does not support batched models, multiple workers, GPU allocation or production SLAs. A generation counter ensures stale idle timers cannot release a newer worker. A timed-out or crashed worker is cleaned up; errors are recorded.

The static browser demo uses a separate equivalent strategy with one Web Worker. Its measured timings include browser worker startup and local model prediction and may vary with caching and device. It does not send model requests over the network; assets are downloaded on load and model parameters on worker startup.

## Scope of each metric

- Child-process active time: from spawn to confirmed stop, including idle time, not CPU core utilization.
- Estimated cost: active wall seconds × hypothetical hourly rate / 3600, no billing quantum or actual charges.
- Request latency: wall time from arrival to response, including serialized lock wait and cold start. In the per-request policy, worker cleanup follows prediction; API latency also includes response and teardown overhead not included in controller timing.
- Startup events: measured spawn-to-ready, not container or remote scheduling delay.
- Error and SLO counters: use successes and failures separately; the recorded baseline has no failures.

## Limitations

A 24-request, six-second experiment is deliberately small. No production workload, GPU capacity, model batching, energy consumption, cost guarantee, marketplace tenancy, or remote provider performance is claimed. The classifier is toy-sized and not an LLM. Browser demo workloads run sequentially with scheduled waits, not as an exact concurrency benchmark. The service should stay on loopback; it has no authentication, rate limit, TLS, request cap for a long-lived process, or durability guarantees.
