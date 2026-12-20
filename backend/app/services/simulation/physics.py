"""Shared deterministic execution-time and affinity physics for ORBIT.

Both the discrete-event simulator and the ML synthetic dataset generator use
these exact equations so model training and runtime simulation stay aligned.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
import numpy as np


# Relative compute throughput multiplier by (workload_type, node_class)
AFFINITY_MATRIX: dict[str, dict[str, float]] = {
    "matrix_multiplication": {
        "compute_optimized": 1.22,
        "balanced": 1.00,
        "memory_optimized": 0.94,
        "eco_efficiency": 0.86,
    },
    "model_training": {
        "compute_optimized": 1.25,
        "balanced": 1.00,
        "memory_optimized": 1.05,
        "eco_efficiency": 0.82,
    },
    "scientific_analysis": {
        "compute_optimized": 1.06,
        "balanced": 1.00,
        "memory_optimized": 1.20,
        "eco_efficiency": 0.88,
    },
    "data_preprocessing": {
        "compute_optimized": 0.98,
        "balanced": 1.10,
        "memory_optimized": 1.12,
        "eco_efficiency": 0.96,
    },
    "batch_inference": {
        "compute_optimized": 1.10,
        "balanced": 1.02,
        "memory_optimized": 0.96,
        "eco_efficiency": 1.14,
    },
}


@dataclass(frozen=True)
class SimNodeState:
    id: str
    name: str
    node_class: str
    cpu_cores: int
    cpu_speed_ghz: float
    memory_gb: float
    idle_power_watts: float
    max_power_watts: float
    network_bandwidth_gbps: float
    enabled: bool


@dataclass(frozen=True)
class SimWorkload:
    id: str
    name: str
    workload_type: str
    cpu_demand_cores: float
    compute_units: float
    memory_gb: float
    input_size_mb: float
    priority: int
    deadline_seconds: float


def get_affinity_factor(workload_type: str, node_class: str) -> float:
    return AFFINITY_MATRIX.get(workload_type, {}).get(node_class, 1.0)


def is_node_eligible(node: SimNodeState, workload: SimWorkload) -> tuple[bool, str]:
    """Check hard enablement and capacity constraints."""
    if not node.enabled:
        return False, f"Node {node.id} is disabled."
    if workload.cpu_demand_cores > node.cpu_cores:
        return (
            False,
            f"CPU demand ({workload.cpu_demand_cores} cores) exceeds {node.id} capacity ({node.cpu_cores} cores).",
        )
    if workload.memory_gb > node.memory_gb:
        return (
            False,
            f"Memory demand ({workload.memory_gb} GB) exceeds {node.id} capacity ({node.memory_gb} GB).",
        )
    return True, ""


def _deterministic_jitter(seed: int, workload_id: str, node_id: str, spread: float = 0.04) -> float:
    digest = hashlib.sha256(f"{seed}:{workload_id}:{node_id}".encode("utf-8")).digest()
    rng_seed = int.from_bytes(digest[:8], "big")
    rng = np.random.default_rng(rng_seed)
    return float(1.0 + rng.uniform(-spread, spread))


def estimate_transfer_time_s(
    input_size_mb: float,
    network_bandwidth_gbps: float,
    network_latency_ms: float = 4.5,
) -> float:
    """Transfer duration based on payload size (MB), link bandwidth (Gbps), and base latency."""
    bandwidth_mb_per_s = max(network_bandwidth_gbps * 125.0, 1.0)  # 1 Gbps = 125 MB/s
    return (input_size_mb / bandwidth_mb_per_s) + (network_latency_ms / 1000.0)


def simulate_execution_duration_s(
    workload: SimWorkload,
    node: SimNodeState,
    queued_tasks: int,
    current_mem_used_pct: float,
    network_latency_ms: float = 4.5,
    seed: int = 42,
    apply_jitter: bool = True,
) -> tuple[float, float]:
    """Return (compute_plus_transfer_time_s, transfer_time_s) for assigning workload to node."""
    affinity = get_affinity_factor(workload.workload_type, node.node_class)
    mem_pressure = max(0.0, min(1.0, (current_mem_used_pct / 100.0) + (workload.memory_gb / max(node.memory_gb, 1.0)) * 0.35))
    contention_penalty = min(0.28, 0.042 * queued_tasks + 0.09 * mem_pressure)

    base_speed_factor = (node.cpu_speed_ghz / 3.0)
    parallel_cores = max(0.5, min(workload.cpu_demand_cores, float(node.cpu_cores)))
    # Diminishing parallel scaling above 1 core via lightweight Amdahl-inspired factor
    effective_cores = parallel_cores ** 0.90
    effective_rate = max(0.25, base_speed_factor * effective_cores * affinity * (1.0 - contention_penalty) * 4.2)

    compute_time_s = workload.compute_units / effective_rate
    transfer_time_s = estimate_transfer_time_s(
        workload.input_size_mb,
        node.network_bandwidth_gbps,
        network_latency_ms,
    )

    jitter = _deterministic_jitter(seed, workload.id, node.id) if apply_jitter else 1.0
    total_time_s = max(0.25, (compute_time_s + transfer_time_s) * jitter)
    return total_time_s, transfer_time_s
