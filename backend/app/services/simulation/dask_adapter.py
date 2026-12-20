"""Optional Dask execution adapter for ORBIT.

The deterministic discrete-event simulator is the primary reproducible engine.
When explicitly enabled (use_dask=True), this adapter can execute lightweight
synthetic compute tasks on a local in-process Dask client to demonstrate real
distributed task-graph orchestration without altering simulated energy claims.
"""

from __future__ import annotations

import time
from typing import Any

from app.core.logging_config import logger


def is_dask_available() -> bool:
    try:
        import dask  # noqa: F401
        return True
    except ImportError:
        return False


def _synthetic_kernel(compute_units: float, workload_type: str) -> dict[str, Any]:
    """Bounded CPU kernel used only to verify Dask task-graph execution."""
    start = time.perf_counter()
    iterations = min(max(int(compute_units * 25), 500), 25_000)
    acc = 0.0
    for i in range(1, iterations + 1):
        acc += (i * 0.0017) ** 0.5
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return {
        "workload_type": workload_type,
        "iterations": iterations,
        "checksum": round(acc, 4),
        "wall_time_ms": round(elapsed_ms, 3),
    }


def execute_assignments_with_dask(assignments: list[dict[str, Any]]) -> dict[str, Any]:
    """Dispatch assigned tasks via Dask delayed graph and collect wall-clock timings."""
    if not is_dask_available():
        return {"executed": False, "reason": "Dask is not installed in this environment."}

    try:
        from dask import delayed, compute

        t0 = time.perf_counter()
        tasks = []
        for item in assignments:
            if item.get("node_id") is not None:
                tasks.append(
                    delayed(_synthetic_kernel)(
                        float(item.get("compute_units", 100.0)),
                        str(item.get("workload_type", "generic")),
                    )
                )

        if not tasks:
            return {"executed": False, "reason": "No assignable workloads to dispatch."}

        results = compute(*tasks, scheduler="threads")
        total_wall_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "executed": True,
            "scheduler": "dask.threaded",
            "tasks_dispatched": len(results),
            "total_wall_time_ms": round(total_wall_ms, 3),
            "note": (
                "Lightweight synthetic kernels executed locally via Dask to validate task-graph dispatch. "
                "Cluster execution times and energy figures remain simulated estimates."
            ),
        }
    except Exception as exc:  # pragma: no cover
        logger.warning("Optional Dask execution failed: %s", exc)
        return {"executed": False, "reason": f"Dask execution error: {exc}"}
