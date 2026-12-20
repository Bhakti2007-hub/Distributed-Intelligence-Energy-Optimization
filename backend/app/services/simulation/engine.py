"""Deterministic discrete-event simulation engine for ORBIT."""

from __future__ import annotations

import numpy as np

from app.schemas.domain import (
    AssignmentOut,
    NodeSimulationMetrics,
    SchedulingStrategy,
    SimulationResultOut,
)
from app.services.energy.estimator import (
    NodePowerSpec,
    build_energy_summary,
    estimate_node_idle_energy_wh,
    estimate_workload_active_energy_wh,
)
from app.services.scheduling.strategies import (
    MLPredictorProtocol,
    NodeRuntimeTracker,
    STRATEGY_LABELS,
    build_scheduler,
)
from app.services.simulation.dask_adapter import execute_assignments_with_dask
from app.services.simulation.physics import SimNodeState, SimWorkload, simulate_execution_duration_s
from app.utils.helpers import round_metric, utc_now


def run_simulation(
    nodes: list[SimNodeState],
    workloads: list[SimWorkload],
    strategy: SchedulingStrategy,
    seed: int = 42,
    network_latency_ms: float = 4.5,
    pue_factor: float = 1.25,
    grid_carbon_g_per_kwh: float = 400.0,
    ml_predictor: MLPredictorProtocol | None = None,
    experiment_name: str | None = None,
    use_dask: bool = False,
) -> SimulationResultOut:
    """Execute a reproducible scheduling simulation over the given nodes and workloads."""
    scheduler = build_scheduler(strategy=strategy, ml_predictor=ml_predictor)
    ordered_workloads = scheduler.order_workloads(workloads)
    trackers = [NodeRuntimeTracker(node=n) for n in sorted(nodes, key=lambda item: item.id)]

    assignments: list[AssignmentOut] = []
    dask_payload: list[dict] = []

    for idx, workload in enumerate(ordered_workloads):
        chosen, reason = scheduler.select_node(workload, trackers, step_index=idx)
        if chosen is None:
            assignments.append(
                AssignmentOut(
                    workload_id=workload.id,
                    workload_name=workload.name,
                    workload_type=workload.workload_type,
                    priority=workload.priority,
                    cpu_demand_cores=workload.cpu_demand_cores,
                    memory_gb=workload.memory_gb,
                    node_id=None,
                    node_name=None,
                    status="unassignable",
                    start_time_s=0.0,
                    execution_time_s=0.0,
                    transfer_time_s=0.0,
                    end_time_s=0.0,
                    estimated_energy_wh=0.0,
                    deadline_met=False,
                    reason=reason,
                )
            )
            continue

        exec_time_s, transfer_time_s = simulate_execution_duration_s(
            workload=workload,
            node=chosen.node,
            queued_tasks=chosen.assigned_count,
            current_mem_used_pct=chosen.current_mem_pct,
            network_latency_ms=network_latency_ms,
            seed=seed,
            apply_jitter=True,
        )

        start_time_s = chosen.available_at_s
        end_time_s = start_time_s + exec_time_s
        power_spec = NodePowerSpec(
            cpu_cores=chosen.node.cpu_cores,
            idle_power_watts=chosen.node.idle_power_watts,
            max_power_watts=chosen.node.max_power_watts,
        )
        _, active_energy_wh = estimate_workload_active_energy_wh(power_spec, workload.cpu_demand_cores, exec_time_s)

        chosen.available_at_s = end_time_s
        chosen.busy_time_s += exec_time_s
        chosen.assigned_count += 1
        chosen.peak_memory_gb = min(chosen.node.memory_gb, max(chosen.peak_memory_gb, workload.memory_gb + chosen.peak_memory_gb * 0.25))
        chosen.cumulative_cpu_core_seconds += exec_time_s * workload.cpu_demand_cores
        chosen.active_energy_wh += active_energy_wh

        deadline_met = end_time_s <= workload.deadline_seconds
        assignments.append(
            AssignmentOut(
                workload_id=workload.id,
                workload_name=workload.name,
                workload_type=workload.workload_type,
                priority=workload.priority,
                cpu_demand_cores=workload.cpu_demand_cores,
                memory_gb=workload.memory_gb,
                node_id=chosen.node.id,
                node_name=chosen.node.name,
                status="completed",
                start_time_s=round_metric(start_time_s, 3),
                execution_time_s=round_metric(exec_time_s, 3),
                transfer_time_s=round_metric(transfer_time_s, 3),
                end_time_s=round_metric(end_time_s, 3),
                estimated_energy_wh=round_metric(active_energy_wh, 4),
                deadline_met=deadline_met,
                reason=reason,
            )
        )
        dask_payload.append(
            {
                "node_id": chosen.node.id,
                "workload_type": workload.workload_type,
                "compute_units": workload.compute_units,
            }
        )

    enabled_trackers = [t for t in trackers if t.node.enabled]
    makespan_s = max((t.available_at_s for t in enabled_trackers), default=0.0)
    completed = [a for a in assignments if a.status == "completed"]
    unassignable = [a for a in assignments if a.status == "unassignable"]

    total_exec_time_s = sum(a.execution_time_s for a in completed)
    avg_exec_time_s = total_exec_time_s / len(completed) if completed else 0.0
    deadline_met_rate = sum(1 for a in completed if a.deadline_met) / len(completed) if completed else 0.0

    # Node metrics & energy rollups
    node_metrics: list[NodeSimulationMetrics] = []
    total_active_energy_wh = 0.0
    total_idle_energy_wh = 0.0
    busy_times: list[float] = []
    cpu_utils: list[float] = []
    mem_utils: list[float] = []

    for tracker in trackers:
        n = tracker.node
        if n.enabled:
            idle_time_s = max(0.0, makespan_s - tracker.busy_time_s)
            power_spec = NodePowerSpec(
                cpu_cores=n.cpu_cores,
                idle_power_watts=n.idle_power_watts,
                max_power_watts=n.max_power_watts,
            )
            idle_energy_wh = estimate_node_idle_energy_wh(power_spec, makespan_s)
            active_energy_wh = tracker.active_energy_wh
            node_total_wh = active_energy_wh + idle_energy_wh
            avg_power_w = (node_total_wh * 3600.0 / makespan_s) if makespan_s > 0 else n.idle_power_watts

            cpu_util_pct = (
                min(100.0, (tracker.cumulative_cpu_core_seconds / (makespan_s * n.cpu_cores)) * 100.0)
                if makespan_s > 0
                else 0.0
            )
            mem_util_pct = min(100.0, (tracker.peak_memory_gb / max(n.memory_gb, 1.0)) * 100.0)

            total_active_energy_wh += active_energy_wh
            total_idle_energy_wh += idle_energy_wh
            busy_times.append(tracker.busy_time_s)
            cpu_utils.append(cpu_util_pct)
            mem_utils.append(mem_util_pct)
        else:
            idle_time_s = 0.0
            idle_energy_wh = 0.0
            active_energy_wh = 0.0
            node_total_wh = 0.0
            avg_power_w = 0.0
            cpu_util_pct = 0.0
            mem_util_pct = 0.0

        node_metrics.append(
            NodeSimulationMetrics(
                node_id=n.id,
                node_name=n.name,
                node_class=n.node_class,
                enabled=n.enabled,
                cpu_cores=n.cpu_cores,
                memory_gb=n.memory_gb,
                assigned_workloads=tracker.assigned_count,
                busy_time_s=round_metric(tracker.busy_time_s, 3),
                idle_time_s=round_metric(idle_time_s, 3),
                cpu_utilization_pct=round_metric(cpu_util_pct, 2),
                memory_utilization_pct=round_metric(mem_util_pct, 2),
                peak_memory_gb=round_metric(tracker.peak_memory_gb, 2),
                active_energy_wh=round_metric(active_energy_wh, 4),
                idle_energy_wh=round_metric(idle_energy_wh, 4),
                total_energy_wh=round_metric(node_total_wh, 4),
                avg_power_watts=round_metric(avg_power_w, 2),
            )
        )

    avg_cpu_util = float(np.mean(cpu_utils)) if cpu_utils else 0.0
    avg_mem_util = float(np.mean(mem_utils)) if mem_utils else 0.0
    if busy_times and np.mean(busy_times) > 0:
        load_imbalance_index = float(np.std(busy_times) / np.mean(busy_times))
    else:
        load_imbalance_index = 0.0

    energy_summary = build_energy_summary(
        active_energy_wh=total_active_energy_wh,
        idle_energy_wh=total_idle_energy_wh,
        completed_count=len(completed),
        pue_factor=pue_factor,
        grid_carbon_g_per_kwh=grid_carbon_g_per_kwh,
        makespan_s=makespan_s,
    )

    dask_status = execute_assignments_with_dask(dask_payload) if use_dask else None
    execution_mode = "dask_hybrid" if (dask_status and dask_status.get("executed")) else "simulation"

    assumptions = [
        f"Deterministic simulation seed = {seed} (identical inputs yield identical outputs).",
        "Hard constraints enforced: disabled nodes never receive workloads; CPU & RAM must fit node capacity.",
        "Execution rate scales with node clock speed, core count (0.90 parallel exponent), workload-node affinity, and queue/memory contention.",
        f"Base network latency = {network_latency_ms} ms; payload transfer scales with node link bandwidth (Gbps).",
        "Load Imbalance Index = std(node busy times) / mean(node busy times); 0.0 denotes perfect balance.",
        "All timing and energy values are simulated estimates, not measurements from physical hardware.",
    ]

    return SimulationResultOut(
        experiment_id=None,
        name=experiment_name or f"{STRATEGY_LABELS[strategy]} Run (seed {seed})",
        strategy=strategy,
        strategy_label=STRATEGY_LABELS[strategy],
        execution_mode=execution_mode,
        is_simulated=True,
        seed=seed,
        timestamp=utc_now(),
        node_count=len(nodes),
        enabled_node_count=len(enabled_trackers),
        workload_count=len(workloads),
        completed_count=len(completed),
        unassignable_count=len(unassignable),
        total_execution_time_s=round_metric(total_exec_time_s, 3),
        makespan_s=round_metric(makespan_s, 3),
        avg_execution_time_s=round_metric(avg_exec_time_s, 3),
        avg_cpu_utilization_pct=round_metric(avg_cpu_util, 2),
        avg_memory_utilization_pct=round_metric(avg_mem_util, 2),
        load_imbalance_index=round_metric(load_imbalance_index, 4),
        deadline_met_rate=round_metric(deadline_met_rate, 4),
        energy=energy_summary,
        node_metrics=node_metrics,
        assignments=assignments,
        assumptions=assumptions,
        dask_status=dask_status,
    )
