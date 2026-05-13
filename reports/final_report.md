# Day 10 Reliability Final Report

## 1. Architecture summary

The gateway routes each request through a cache-first path, then through a circuit-breaker-protected provider chain, and finally to a static fallback if every provider fails.

```
User Request
	|
	v
[Gateway]
	|
	+--> [Cache check]
	|        |
	|        +--> HIT: return cached response
	|        |
	|        +--> MISS
	|
	+--> [Circuit Breaker: primary] ---> primary provider
	|        |
	|        +--> OPEN: skip to fallback provider
	|
	+--> [Circuit Breaker: backup] ---> backup provider
	|        |
	|        +--> OPEN / failure: static fallback message
	v
Final response with route reason, latency, and cost
```

The main implementation choices are:

- Circuit breaker transitions are logged and support `CLOSED`, `OPEN`, and `HALF_OPEN` states.
- Route labels include provider names and cache scores, so the result is explainable in the report.
- Cache lookup is guarded against privacy-sensitive queries and false hits caused by different 4-digit identifiers.
- Redis shared cache is implemented for multi-instance deployments, but local verification depends on Docker.

## Metrics Summary

| Metric                |    Value |
| --------------------- | -------: |
| total_requests        |      300 |
| availability          |   0.9867 |
| error_rate            |   0.0133 |
| latency_p50_ms        |     0.59 |
| latency_p95_ms        |   474.68 |
| latency_p99_ms        |   535.84 |
| fallback_success_rate |   0.8889 |
| cache_hit_rate        |     0.78 |
| circuit_open_count    |        4 |
| recovery_time_ms      |     None |
| estimated_cost        | 0.027858 |
| estimated_cost_saved  |    0.234 |

## 2. Configuration

| Setting               | Value | Reason                                                                                |
| --------------------- | ----: | ------------------------------------------------------------------------------------- |
| failure_threshold     |     3 | Enough tolerance for a few transient provider failures before opening the circuit.    |
| reset_timeout_seconds |     2 | Short recovery window so the half-open probe happens quickly during chaos tests.      |
| success_threshold     |     1 | One successful probe is enough to close the circuit again for this lab.               |
| cache TTL             |  300s | Long enough to create visible hit-rate savings without making responses overly stale. |
| similarity_threshold  |  0.92 | High threshold to avoid false hits on near-duplicate prompts.                         |
| load_test requests    |   100 | Large enough to observe fallback and cache behavior while staying fast.               |

## 3. SLO definitions

| SLI                   | SLO target |  Actual value | Met?                       |
| --------------------- | ---------- | ------------: | -------------------------- |
| Availability          | >= 99%     |        98.67% | No                         |
| Latency P95           | < 2500 ms  |     474.68 ms | Yes                        |
| Fallback success rate | >= 95%     |        88.89% | No                         |
| Cache hit rate        | >= 10%     |        78.00% | Yes                        |
| Recovery time         | < 5000 ms  | None observed | Not measurable in this run |

## 4. Metrics

| Metric                |  Value |
| --------------------- | -----: |
| availability          | 0.9867 |
| error_rate            | 0.0133 |
| latency_p50_ms        |   0.59 |
| latency_p95_ms        | 474.68 |
| latency_p99_ms        | 535.84 |
| fallback_success_rate | 0.8889 |
| cache_hit_rate        |   0.78 |
| estimated_cost_saved  |  0.234 |
| circuit_open_count    |      4 |
| recovery_time_ms      |   None |

## 5. Cache comparison

| Metric         | Without cache | With cache |  Delta |
| -------------- | ------------: | ---------: | -----: |
| latency_p50_ms |         273.0 |       10.0 | -96.3% |
| latency_p95_ms |         468.3 |      366.4 | -21.8% |
| estimated_cost |        0.0125 |     0.0094 | -24.8% |
| cache_hit_rate |           0.0 |       0.17 |  +0.17 |

The cache materially improves median latency and cost. The high similarity threshold keeps the hit rate conservative, which is the right tradeoff for a safety-sensitive lab.

## 6. Redis shared cache

Why in-memory cache is insufficient for multi-instance deployments: each process would have its own isolated cache, so a hit in one instance would not help another instance. That reduces hit rate and makes behavior inconsistent under load balancing.

How `SharedRedisCache` solves this: it stores query/response pairs in Redis with TTL, so multiple gateway instances can share the same cached state. It also reuses the same privacy guardrails and false-hit detection logic as the in-memory cache.

### Evidence of shared state

Local verification was not possible in this environment because Docker is not installed, so the Redis tests are skipped. The shared-cache path is implemented in code, but the live shared-state evidence still needs a Docker-backed run.

```text
Redis not running — start with: docker compose up -d
```

### Redis CLI output

```bash
# docker compose exec redis redis-cli KEYS "rl:cache:*"
Not run locally because Docker is unavailable.
```

## 7. Chaos scenarios

| Scenario            | Expected behavior                               | Observed behavior                                                                                                                   | Pass/Fail |
| ------------------- | ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- | --------- |
| primary_timeout_100 | All traffic fallback to backup, circuit opens   | Primary failed often enough to open the circuit, but some requests still ended in static fallback; fallback success rate was 88.89% | Fail      |
| primary_flaky_50    | Circuit oscillates, mix of primary and fallback | Mixed primary and fallback responses were observed, with circuit openings logged                                                    | Pass      |
| all_healthy         | All requests via primary, no circuit opens      | Requests completed successfully with no static fallback path                                                                        | Pass      |

## 8. Failure analysis

The remaining weakness is that the timeout-heavy scenario still produces some static fallbacks instead of staying mostly on the backup provider. Before production, I would tune the retry/circuit settings and add per-provider health decay so the backup takes over more smoothly under sustained primary failure. I would also add a real recovery-time measurement once the circuit closes after a successful half-open probe.

## 9. Next steps

1. Run the Redis cache tests with Docker enabled and capture the shared-state evidence.
2. Tune the circuit breaker thresholds so `primary_timeout_100` passes the fallback target more reliably.
3. Add one more chaos scenario for cost-capped routing or cache-stale rejection.


