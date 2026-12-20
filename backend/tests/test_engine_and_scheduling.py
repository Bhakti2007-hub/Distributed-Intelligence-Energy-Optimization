"""Unit tests for scheduling algorithms, constraints, reproducibility, and energy math."""

from __future__ import annotations

import pytest

from app.schemas.domain import SchedulingStrategy
from app.services.energy.estimator import (
    NodePowerSpec,
    build_energy_summary,
    estimate_node_idle_energy_wh,
    estimate_workload_active_energy_wh,
)
from app.services.simulation.engine import run_simulation
from app.services.simulation.physics import SimNodeState, SimWorkload


def _sample_nodes() -> list[SimNodeState]:
    return [
        SimNodeState("N1", "Compute-1", "compute_optimized", 16, 3.8, 64.0, 80.0, 300.0, 25.0, True),
        SimNodeState("N2", "Memory-2", "memory_optimized", 8, 3.0, 128.0, 82.0, 250.0, 20.0, True),
        SimNodeState("N3", "Eco-3", "eco_efficiency", 4, 2.6, 16.0, 35.0, 120.0, 10.0, True),
        SimNodeState("N4", "Disabled-4", "compute_optimized", 32, 4.0, 256.0, 90.0, 320.0, 40.0, False),
    ]


def _sample_workloads() -> list[SimWorkload]:
    return [
        SimWorkload("W1", "MatMul", "matrix_multiplication", 8.0, 400.0, 16.0, 500.0, 4, 100.0),
        SimWorkload("W2", "HighMem Sci", "scientific_analysis", 4.0, 500.0, 96.0, 1800.0, 5, 180.0),
        SimWorkload("W3", "Infer", "batch_inference", 2.0, 120.0, 4.0, 200.0, 3, 60.0),
        SimWorkload("W4", "Oversized", "model_training", 64.0, 1200.0, 512.0, 4000.0, 5, 300.0),
    ]


@pytest.mark.parametrize(
    "strategy",
    [
        SchedulingStrategy.ROUND_ROBIN,
        SchedulingStrategy.FCFS,
        SchedulingStrategy.LEAST_LOADED,
    ],
)
def test_constraints_and_valid_statuses(strategy: SchedulingStrategy):
    nodes = _sample_nodes()
    workloads = _sample_workloads()
    node_map = {n.id: n for n in nodes}
    wl_map = {w.id: w for w in workloads}

    result = run_simulation(nodes=nodes, workloads=workloads, strategy=strategy, seed=42)

    assert result.workload_count == len(workloads)
    assert result.completed_count == 3
    assert result.unassignable_count == 1
    assert len(result.assignments) == len(workloads)

    for assign in result.assignments:
        assert assign.status in {"completed", "unassignable"}
        wl = wl_map[assign.workload_id]
        if assign.status == "completed":
            assert assign.node_id is not None
            assigned_node = node_map[assign.node_id]
            # Disabled nodes must NEVER be assigned
            assert assigned_node.enabled is True
            # Capacity constraints must be respected
            assert wl.cpu_demand_cores <= assigned_node.cpu_cores
            assert wl.memory_gb <= assigned_node.memory_gb
            assert assign.execution_time_s > 0
            assert assign.estimated_energy_wh > 0
        else:
            assert assign.node_id is None
            assert assign.workload_id == "W4"
            assert "No enabled node" in assign.reason


def test_simulation_reproducibility():
    nodes = _sample_nodes()
    workloads = _sample_workloads()

    r1 = run_simulation(nodes, workloads, SchedulingStrategy.LEAST_LOADED, seed=123)
    r2 = run_simulation(nodes, workloads, SchedulingStrategy.LEAST_LOADED, seed=123)

    assert r1.makespan_s == r2.makespan_s
    assert r1.energy.total_energy_wh == r2.energy.total_energy_wh
    assert [(a.workload_id, a.node_id, a.execution_time_s) for a in r1.assignments] == [
        (a.workload_id, a.node_id, a.execution_time_s) for a in r2.assignments
    ]


def test_energy_estimation_equations_and_disclaimer():
    spec = NodePowerSpec(cpu_cores=8, idle_power_watts=50.0, max_power_watts=250.0)
    # Full CPU demand for 3600 s => active power = 200 W => 200 Wh active
    active_w, active_wh = estimate_workload_active_energy_wh(spec, cpu_demand_cores=8.0, execution_time_s=3600.0)
    assert active_w == pytest.approx(200.0, rel=1e-4)
    assert active_wh == pytest.approx(200.0, rel=1e-4)

    idle_wh = estimate_node_idle_energy_wh(spec, observation_window_s=3600.0)
    assert idle_wh == pytest.approx(50.0, rel=1e-4)

    summary = build_energy_summary(
        active_energy_wh=200.0,
        idle_energy_wh=50.0,
        completed_count=5,
        pue_factor=1.2,
        grid_carbon_g_per_kwh=400.0,
        makespan_s=3600.0,
    )
    assert summary.is_simulated_estimate is True
    assert summary.it_energy_wh == pytest.approx(250.0)
    assert summary.total_energy_wh == pytest.approx(300.0)
    assert summary.pue_overhead_wh == pytest.approx(50.0)
    assert summary.energy_per_workload_wh == pytest.approx(60.0)
    # 0.3 kWh * 400 g/kWh = 120 gCO2e
    assert summary.estimated_co2_g == pytest.approx(120.0)
    assert "not readings from physical power meters" in summary.disclaimer.lower()
