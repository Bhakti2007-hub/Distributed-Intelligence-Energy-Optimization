"""Scheduling strategies for ORBIT.

Implements four scheduling algorithms:
1. Round Robin (RR)
2. First Come First Served (FCFS)
3. Least Loaded Node (LLN)
4. ML-Based Intelligent Scheduling (using trained Scikit-learn execution-time predictor)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.schemas.domain import SchedulingStrategy
from app.services.energy.estimator import NodePowerSpec, estimate_workload_active_energy_wh
from app.services.simulation.physics import SimNodeState, SimWorkload, is_node_eligible


STRATEGY_LABELS: dict[SchedulingStrategy, str] = {
    SchedulingStrategy.ROUND_ROBIN: "Round Robin",
    SchedulingStrategy.FCFS: "First Come First Served",
    SchedulingStrategy.LEAST_LOADED: "Least Loaded Node",
    SchedulingStrategy.ML_INTELLIGENT: "ML Intelligent Scheduler",
}


@dataclass
class NodeRuntimeTracker:
    node: SimNodeState
    available_at_s: float = 0.0
    busy_time_s: float = 0.0
    assigned_count: int = 0
    peak_memory_gb: float = 0.0
    cumulative_cpu_core_seconds: float = 0.0
    active_energy_wh: float = 0.0

    @property
    def current_mem_pct(self) -> float:
        return min(100.0, (self.peak_memory_gb / max(self.node.memory_gb, 1.0)) * 100.0)


class MLPredictorProtocol(Protocol):
    def predict_execution_time(
        self,
        workload: SimWorkload,
        node: SimNodeState,
        current_node_utilization_pct: float,
        queued_tasks: int,
        historical_avg_exec_s: float,
    ) -> float: ...


class BaseScheduler:
    strategy: SchedulingStrategy

    def order_workloads(self, workloads: list[SimWorkload]) -> list[SimWorkload]:
        return list(workloads)

    def select_node(
        self,
        workload: SimWorkload,
        trackers: list[NodeRuntimeTracker],
        step_index: int,
    ) -> tuple[NodeRuntimeTracker | None, str]:
        raise NotImplementedError


def _eligible_trackers(workload: SimWorkload, trackers: list[NodeRuntimeTracker]) -> list[NodeRuntimeTracker]:
    return [t for t in trackers if is_node_eligible(t.node, workload)[0]]


def _ineligible_summary(workload: SimWorkload, trackers: list[NodeRuntimeTracker]) -> str:
    enabled = [t for t in trackers if t.node.enabled]
    if not enabled:
        return "All cluster nodes are currently disabled."
    max_cpu = max(t.node.cpu_cores for t in enabled)
    max_mem = max(t.node.memory_gb for t in enabled)
    return (
        f"No enabled node fits demand ({workload.cpu_demand_cores} cores / {workload.memory_gb} GB). "
        f"Max enabled node: {max_cpu} cores / {max_mem} GB."
    )


class RoundRobinScheduler(BaseScheduler):
    """Cycles across eligible nodes strictly in deterministic rotation order."""

    strategy = SchedulingStrategy.ROUND_ROBIN

    def __init__(self) -> None:
        self._cursor = 0

    def select_node(
        self,
        workload: SimWorkload,
        trackers: list[NodeRuntimeTracker],
        step_index: int,
    ) -> tuple[NodeRuntimeTracker | None, str]:
        eligible = _eligible_trackers(workload, trackers)
        if not eligible:
            return None, _ineligible_summary(workload, trackers)

        total = len(trackers)
        for offset in range(total):
            candidate = trackers[(self._cursor + offset) % total]
            if is_node_eligible(candidate.node, workload)[0]:
                self._cursor = ((self._cursor + offset) + 1) % total
                return candidate, f"Round Robin cursor selected {candidate.node.id} (rotation slot #{step_index + 1})."

        return eligible[0], f"Round Robin fallback selected {eligible[0].node.id}."


class FCFSScheduler(BaseScheduler):
    """Processes workloads in arrival order and assigns each to the earliest-available eligible node."""

    strategy = SchedulingStrategy.FCFS

    def select_node(
        self,
        workload: SimWorkload,
        trackers: list[NodeRuntimeTracker],
        step_index: int,
    ) -> tuple[NodeRuntimeTracker | None, str]:
        eligible = _eligible_trackers(workload, trackers)
        if not eligible:
            return None, _ineligible_summary(workload, trackers)

        chosen = min(eligible, key=lambda t: (t.available_at_s, t.node.id))
        return (
            chosen,
            f"FCFS dispatched arrival #{step_index + 1} to earliest free node {chosen.node.id} (free at {chosen.available_at_s:.1f}s).",
        )


class LeastLoadedScheduler(BaseScheduler):
    """Balances normalized queue load and CPU/memory pressure across eligible nodes."""

    strategy = SchedulingStrategy.LEAST_LOADED

    def order_workloads(self, workloads: list[SimWorkload]) -> list[SimWorkload]:
        # Higher priority and tighter deadlines dispatch first when tie-breaking
        return sorted(workloads, key=lambda w: (-w.priority, w.deadline_seconds, w.id))

    def select_node(
        self,
        workload: SimWorkload,
        trackers: list[NodeRuntimeTracker],
        step_index: int,
    ) -> tuple[NodeRuntimeTracker | None, str]:
        eligible = _eligible_trackers(workload, trackers)
        if not eligible:
            return None, _ineligible_summary(workload, trackers)

        def load_score(t: NodeRuntimeTracker) -> tuple[float, float, str]:
            cpu_fit_ratio = workload.cpu_demand_cores / float(t.node.cpu_cores)
            mem_fit_ratio = workload.memory_gb / float(t.node.memory_gb)
            capacity_penalty = 12.0 * cpu_fit_ratio + 6.0 * mem_fit_ratio
            score = t.available_at_s + (t.assigned_count * 4.5) + capacity_penalty
            return (score, t.available_at_s, t.node.id)

        chosen = min(eligible, key=load_score)
        return (
            chosen,
            f"Least Loaded balanced queue time ({chosen.available_at_s:.1f}s) & capacity ratio on {chosen.node.id}.",
        )


class MLIntelligentScheduler(BaseScheduler):
    """Uses trained Scikit-learn execution-time predictions plus energy & queue cost."""

    strategy = SchedulingStrategy.ML_INTELLIGENT

    def __init__(self, predictor: MLPredictorProtocol, energy_weight: float = 0.30, balance_weight: float = 0.25) -> None:
        self.predictor = predictor
        self.energy_weight = energy_weight
        self.balance_weight = balance_weight

    def order_workloads(self, workloads: list[SimWorkload]) -> list[SimWorkload]:
        # Dispatch critical & larger jobs first so ML can optimize placement early
        return sorted(workloads, key=lambda w: (-w.priority, -w.compute_units, w.deadline_seconds, w.id))

    def select_node(
        self,
        workload: SimWorkload,
        trackers: list[NodeRuntimeTracker],
        step_index: int,
    ) -> tuple[NodeRuntimeTracker | None, str]:
        eligible = _eligible_trackers(workload, trackers)
        if not eligible:
            return None, _ineligible_summary(workload, trackers)

        max_busy = max((t.available_at_s for t in eligible), default=1.0)
        mean_busy = sum(t.available_at_s for t in eligible) / len(eligible)
        candidates: list[tuple[float, NodeRuntimeTracker, float, float]] = []

        for tracker in eligible:
            util_pct = min(100.0, (tracker.available_at_s / max(max_busy, 1.0)) * 100.0) if max_busy > 0 else 0.0
            hist_exec_s = (
                tracker.busy_time_s / tracker.assigned_count if tracker.assigned_count > 0 else 18.0
            )
            pred_exec_s = max(
                0.25,
                self.predictor.predict_execution_time(
                    workload=workload,
                    node=tracker.node,
                    current_node_utilization_pct=util_pct,
                    queued_tasks=tracker.assigned_count,
                    historical_avg_exec_s=hist_exec_s,
                ),
            )
            power_spec = NodePowerSpec(
                cpu_cores=tracker.node.cpu_cores,
                idle_power_watts=tracker.node.idle_power_watts,
                max_power_watts=tracker.node.max_power_watts,
            )
            _, est_energy_wh = estimate_workload_active_energy_wh(power_spec, workload.cpu_demand_cores, pred_exec_s)

            projected_finish = tracker.available_at_s + pred_exec_s
            deadline_penalty = max(0.0, projected_finish - workload.deadline_seconds) * 0.8
            balance_penalty = max(0.0, tracker.available_at_s - mean_busy) * self.balance_weight
            # Energy converted to equivalent time-cost penalty for composite multi-objective score
            energy_penalty = est_energy_wh * 12.0 * self.energy_weight
            composite_score = projected_finish + energy_penalty + balance_penalty + deadline_penalty
            candidates.append((composite_score, tracker, pred_exec_s, est_energy_wh))

        best_score, chosen, pred_s, est_wh = min(candidates, key=lambda x: (x[0], x[1].node.id))
        return (
            chosen,
            f"ML Scheduler chose {chosen.node.id} (pred exec {pred_s:.1f}s, est active {est_wh:.3f} Wh, score {best_score:.1f}).",
        )


def build_scheduler(
    strategy: SchedulingStrategy,
    ml_predictor: MLPredictorProtocol | None = None,
) -> BaseScheduler:
    if strategy == SchedulingStrategy.ROUND_ROBIN:
        return RoundRobinScheduler()
    if strategy == SchedulingStrategy.FCFS:
        return FCFSScheduler()
    if strategy == SchedulingStrategy.LEAST_LOADED:
        return LeastLoadedScheduler()
    if strategy == SchedulingStrategy.ML_INTELLIGENT:
        if ml_predictor is None:
            raise ValueError("ML predictor is required for ml_intelligent strategy.")
        return MLIntelligentScheduler(ml_predictor)
    raise ValueError(f"Unsupported scheduling strategy: {strategy}")
