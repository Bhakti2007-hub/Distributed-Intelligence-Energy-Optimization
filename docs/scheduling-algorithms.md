# Scheduling Algorithms

All four scheduling algorithms enforce identical hard constraints before evaluating candidate nodes:

1. **Enablement**: Disabled nodes (`enabled = false`) are never eligible.
2. **CPU Capacity**: `workload.cpu_demand_cores <= node.cpu_cores`.
3. **Memory Capacity**: `workload.memory_gb <= node.memory_gb`.

If no enabled node satisfies these constraints, the workload receives status `unassignable` along with a human-readable explanation.

---

## 1. Round Robin (`round_robin`)

Cycles through cluster nodes in deterministic rotation order using a moving cursor, advancing past ineligible nodes. Provides predictable, low-overhead dispatch and serves as the comparison baseline.

- **Ordering**: Preserves arrival order.
- **Strength**: Simple, deterministic fairness in task count.
- **Weakness**: Ignores heterogeneous node speed, workload size, affinity, and power envelopes.

## 2. First Come First Served (`fcfs`)

Processes workloads strictly in arrival order and assigns each workload to the eligible node with the earliest `available_at_s` timestamp (tie-broken by `node_id`).

- **Ordering**: Arrival order.
- **Strength**: Avoids starvation for early arrivals.
- **Weakness**: Heavy head-of-line jobs can delay smaller urgent workloads; ignores energy cost.

## 3. Least Loaded Node (`least_loaded`)

Prioritizes higher-priority and tighter-deadline workloads first, then chooses the eligible node minimizing a normalized queue-and-capacity score:

```text
score = available_at_s + (assigned_count × 4.5) + 12.0 × (cpu_demand / node_cores) + 6.0 × (mem_demand / node_memory)
```

- **Strength**: Balances busy times and avoids saturating smaller nodes with oversized tasks.
- **Weakness**: Heuristic weights do not explicitly model workload-class affinity or dynamic power curves.

## 4. ML-Based Intelligent Scheduling (`ml_intelligent`)

Dispatches critical and compute-heavy workloads first, then queries the persisted Scikit-learn regression model for each eligible node to predict `execution_time_s` using workload, node capacity, utilization, queue depth, and historical runtime features.

Each eligible node is ranked by a multi-objective composite score:

```text
projected_finish = available_at_s + predicted_exec_time_s
energy_penalty   = estimated_active_energy_wh × 12.0 × 0.30
balance_penalty  = max(0, available_at_s - mean_busy_s) × 0.25
deadline_penalty = max(0, projected_finish - deadline_seconds) × 0.80
score            = projected_finish + energy_penalty + balance_penalty + deadline_penalty
```

- **Strength**: Accounts for workload-node affinity, predicted latency, queue balance, deadline risk, and estimated active energy simultaneously.
- **Requirement**: Requires a trained model artifact (`POST /api/ml/train`); otherwise marked unavailable in comparisons and returns HTTP `409` on direct execution.
