"""Transparent energy estimation model for ORBIT.

IMPORTANT: All outputs are analytical ESTIMATES computed from configurable power
envelope assumptions. They are NOT physical watt-meter or RAPL measurements.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.domain import EnergySummary
from app.utils.helpers import round_metric


ENERGY_METHODOLOGY_NAME = "Linear-Dynamic CMOS Power Envelope + PUE Model (Simulated Estimate)"

ENERGY_DISCLAIMER = (
    "All energy and CO2 values are simulated estimates derived from configured idle/max "
    "node power envelopes, execution duration, PUE, and grid carbon intensity. "
    "They are not readings from physical power meters."
)


@dataclass(frozen=True)
class NodePowerSpec:
    cpu_cores: int
    idle_power_watts: float
    max_power_watts: float


def estimate_workload_active_energy_wh(
    node: NodePowerSpec,
    cpu_demand_cores: float,
    execution_time_s: float,
) -> tuple[float, float]:
    """Estimate active dynamic power (W) and energy (Wh) for one workload.

    Uses a mildly super-linear utilization curve u^1.1 to reflect dynamic
    switching and thermal leakage as core utilization approaches capacity.
    """
    if execution_time_s <= 0 or node.cpu_cores <= 0:
        return 0.0, 0.0

    utilization = max(0.0, min(1.0, cpu_demand_cores / float(node.cpu_cores)))
    dynamic_span = max(0.0, node.max_power_watts - node.idle_power_watts)
    active_power_watts = dynamic_span * (utilization ** 1.1)
    active_energy_wh = (active_power_watts * execution_time_s) / 3600.0
    return active_power_watts, active_energy_wh


def estimate_node_idle_energy_wh(node: NodePowerSpec, observation_window_s: float) -> float:
    """Estimate baseline idle energy (Wh) drawn over the simulation makespan."""
    if observation_window_s <= 0:
        return 0.0
    return (node.idle_power_watts * observation_window_s) / 3600.0


def build_energy_summary(
    active_energy_wh: float,
    idle_energy_wh: float,
    completed_count: int,
    pue_factor: float,
    grid_carbon_g_per_kwh: float,
    makespan_s: float,
) -> EnergySummary:
    """Aggregate cluster-wide estimated energy metrics and document assumptions."""
    it_energy_wh = active_energy_wh + idle_energy_wh
    total_energy_wh = it_energy_wh * pue_factor
    pue_overhead_wh = total_energy_wh - it_energy_wh
    energy_per_workload_wh = total_energy_wh / completed_count if completed_count > 0 else 0.0
    estimated_co2_g = (total_energy_wh / 1000.0) * grid_carbon_g_per_kwh

    assumptions = [
        "Active dynamic power = (P_max - P_idle) × min(1, cpu_demand / node_cores)^1.1.",
        f"Every enabled node draws baseline idle power for the full makespan ({round_metric(makespan_s, 2)} s).",
        f"Power Usage Effectiveness (PUE) overhead factor applied: {round_metric(pue_factor, 2)}×.",
        f"Grid carbon intensity assumption: {round_metric(grid_carbon_g_per_kwh, 1)} gCO₂e/kWh (simulated).",
        "Energy units: Watt-hours (Wh); carbon units: grams CO₂ equivalent (gCO₂e).",
        "No physical hardware telemetry is claimed; values enable fair relative strategy comparison.",
    ]

    return EnergySummary(
        methodology=ENERGY_METHODOLOGY_NAME,
        is_simulated_estimate=True,
        disclaimer=ENERGY_DISCLAIMER,
        active_energy_wh=round_metric(active_energy_wh, 4),
        idle_energy_wh=round_metric(idle_energy_wh, 4),
        it_energy_wh=round_metric(it_energy_wh, 4),
        pue_overhead_wh=round_metric(pue_overhead_wh, 4),
        total_energy_wh=round_metric(total_energy_wh, 4),
        energy_per_workload_wh=round_metric(energy_per_workload_wh, 4),
        estimated_co2_g=round_metric(estimated_co2_g, 4),
        pue_factor=round_metric(pue_factor, 3),
        grid_carbon_g_per_kwh=round_metric(grid_carbon_g_per_kwh, 1),
        assumptions=assumptions,
    )
