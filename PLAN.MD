# LibraFlow: MIT / IIT B.Tech CSE Capstone Integration Plan

This plan elevates **LibraFlow** from a well-structured backend into a **research-grade, verifiable distributed systems + applied ML capstone** with measurable invariants, formal algorithms, and reproducible benchmarks.

---

## Phase 1: Distributed Systems & Consistency Guarantees

### 1.1 End-to-End Idempotency + Transactional Outbox
- **What it does**:
  - Enforces `Idempotency-Key` middleware/dependency on mutating endpoints (`/circulation/issue`, `/circulation/return`, `/billing/pay`) backed by `IdempotencyStore` (Redis + in-memory fallback).
  - Writes domain state + outbox event in the same database transaction (`OutboxRepository`), and `OutboxRelay` publishes to `RedisStreamsEventBus` with at-least-once delivery and idempotent consumers.
- **Use**: Prevents double-checkouts, duplicate fine payments, and lost domain events under network retries or worker crashes.
- **Benefit**: Demonstrates **exactly-once side effects** and **transactional outbox**—core distributed systems concepts expected in top-tier systems capstones.

### 1.2 Saga Pattern for Inter-Branch Transfers
- **What it does**:
  - Models branch-to-branch book transfers as an explicit state machine (`REQUESTED → RESERVED_AT_SOURCE → IN_TRANSIT → COMPLETED`, with `COMPENSATING → CANCELLED` on failure/timeout).
- **Use**: Ensures inventory across branches never leaks or double-counts if a transfer fails mid-way.
- **Benefit**: Replaces ad-hoc state updates with a **formal Saga orchestration/choreography** pattern.

### 1.3 Redis Sliding-Window / Token-Bucket Rate Limiter
- **What it does**:
  - Adds per-user / per-IP rate limiting middleware in `libflow/api/` using atomic Redis Lua/pipeline operations (with in-memory fallback), returning `429 Too Many Requests` + `Retry-After`.
- **Use**: Protects the API and database lock pool from burst traffic and noisy-neighbor contention.
- **Benefit**: Enables **tail-latency (p95/p99) stability** experiments under overload.

---

## Phase 2: Algorithms & Applied ML Depth

### 2.1 Min-Cost Flow / Linear Programming Branch Rebalancer
- **What it does**:
  - Upgrades `libflow/ai/rebalancer.py` to formulate branch inventory rebalancing as a **Minimum-Cost Flow / Linear Program** using `scipy.optimize.linprog` (already in the environment), minimizing:
    $$\sum_{(i,j)} c_{ij} x_{ij} + \sum_j p_j \cdot \text{shortage}_j$$
    subject to source supply, destination demand, and transfer capacity constraints.
- **Use**: Computes provably optimal inter-branch book transfers rather than greedy heuristics.
- **Benefit**: Provides a **mathematically optimal baseline** you can compare against greedy rebalancing in your thesis/evaluation chapter.

### 2.2 ML Pipeline Versioning, Calibration & Drift Detection
- **What it does**:
  - Adds a reproducible training/evaluation script for `RiskAssessmentModel` outputting **ROC-AUC, PR-AUC, and Brier calibration score**.
  - Adds **Population Stability Index (PSI) / KS-test drift detection** on incoming borrower features, exporting drift gauges to Prometheus (`/metrics`).
- **Use**: Detects when borrower behavior shifts from the training distribution.
- **Benefit**: Elevates the ML component from a static pickle file to **production MLOps with quantitative evaluation**.

### 2.3 Empirical DSA Complexity Benchmarks
- **What it does**:
  - Adds scaling benchmarks in `benchmarks/` measuring latency and memory across $N \in \{10^2, 10^3, 10^4, 10^5\}$ for `Trie`, `InvertedIndex`, `PriorityQueue`, and `BookGraph`.
- **Use**: Empirically validates theoretical $O(\log N)$ / $O(|q|)$ complexity claims.
- **Benefit**: Produces publication-ready **scaling tables/plots** for your project report.

---

## Phase 3: Observability, Chaos Engineering & Evaluation

### 3.1 OpenTelemetry Distributed Tracing
- **What it does**:
  - Instruments FastAPI, SQLAlchemy, Redis, and `OutboxRelay` with `opentelemetry-api` / `opentelemetry-sdk` (note: `opentelemetry-api` is already installed), propagating trace context across HTTP → DB → Outbox → EventBus.
- **Use**: Visualizes end-to-end request latency breakdown (lock wait vs. DB commit vs. cache).
- **Benefit**: Demonstrates **production-grade observability** and pinpoints bottlenecks.

### 3.2 Automated Chaos & Fault-Injection Suite
- **What it does**:
  - Extends `benchmarks/chaos_resilience_test.py` to inject:
    1. Redis outage mid-request (verifying graceful circuit-breaker fallback).
    2. `OutboxRelay` crash mid-batch (verifying zero lost events on restart).
    3. 50–200 concurrent checkout threads (verifying 1 winner, 0 data corruption).
- **Use**: Proves system resilience invariants under real failure modes.
- **Benefit**: Turns qualitative claims ("fault-tolerant") into **automated, reproducible pass/fail experiments**.

---

## Recommended Execution Order
1. **Phase 2.1 (LP Rebalancer)** + **Phase 2.3 (DSA Benchmarks)** — high academic value, zero new infra needed.
2. **Phase 1.1 (Idempotency + Outbox wiring)** + **Phase 3.2 (Chaos Suite)** — proves distributed consistency.
3. **Phase 1.3 (Rate Limiter)** + **Phase 3.1 (OpenTelemetry)** + **Phase 2.2 (ML Drift/Calibration)** — completes production readiness & evaluation metrics.
