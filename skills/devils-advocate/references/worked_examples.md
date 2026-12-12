# Worked Examples — The Devil's Advocate

## Example 1: Event-Sourced Microservice Split vs Modular Monolith

### Input Command
```bash
devil --no-color --verbose demo
```

### Expected Verdict
- **Grounded IN**: `["A2", "A4", "A7"]`
  - `A2`: Modular monolith keeps checkout p99 under 45ms (strict, evidenced by `EV-BENCH-01`).
  - `A4`: Measured 72ms p99 on Kafka+outbox split refutes sub-20ms claims (`EV-BENCH-01`).
  - `A7`: Q4 postmortem Saga schema drift undercuts `A1`'s independent deploy inference (`EV-POST-02`).
- **Grounded OUT**: `["A1", "A3"]`
  - `A3` is defeated by `A4` (rebuttal).
  - `A1` is defeated by `A7` (undercut).
- **Grounded UNDECIDED**: `["A5", "A6"]`
  - `A5` (6-engineer SRE capacity limit) and `A6` (managed bus automation) form a mutual attack cycle with hypothetical premises.
- **Preferred Extensions**:
  - `["A2", "A4", "A5", "A7"]`
  - `["A2", "A4", "A6", "A7"]`
- **Minimal Missing Evidence**:
  - Verify `A5.P5a` (opponent burden) or `A6.P6a` (proponent burden) with an incident paging receipt to collapse the cycle.

## Example 2: Custom Trial via CLI
```bash
devil challenge --trial-id cache-rfc --proposition "Adopt distributed Redis cluster over local LRU"
devil add-argument --trial-id cache-rfc --arg-id C1 --claim "Local LRU avoids network hops" --stance con --premise "Single-node memory fits 80% working set" --evidenced --rule-kind strict
devil add-argument --trial-id cache-rfc --arg-id C2 --claim "Redis cluster shares cache across replicas" --stance pro --premise "Cross-AZ replication latency stays under 2ms"
devil attack --trial-id cache-rfc --attack-id K1 --attacker C1 --target C2 --kind rebuttal --target-ref C2 --rationale "Network hop exceeds local RAM access"
devil verdict --trial-id cache-rfc --format markdown
```
