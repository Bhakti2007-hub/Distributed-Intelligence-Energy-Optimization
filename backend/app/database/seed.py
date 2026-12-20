"""Default seed data and predefined workload templates for ORBIT.

All seeded cluster nodes and demonstration workloads are explicitly labeled
as simulated demonstration data so they are never confused with physical hardware.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.db_models import ClusterConfigModel, ComputeNodeModel, WorkloadModel
from app.schemas.domain import WorkloadTemplateOut, WorkloadType


WORKLOAD_TEMPLATES: list[WorkloadTemplateOut] = [
    WorkloadTemplateOut(
        key="matrix_multiplication",
        name="Matrix Multiplication (4096×4096 FP32)",
        workload_type=WorkloadType.MATRIX_MULTIPLICATION,
        description="Dense linear algebra kernel sensitive to CPU frequency and core count.",
        cpu_demand_cores=4.0,
        compute_units=420.0,
        memory_gb=12.0,
        input_size_mb=512.0,
        priority=3,
        deadline_seconds=90.0,
    ),
    WorkloadTemplateOut(
        key="data_preprocessing",
        name="Telemetry ETL & Normalization",
        workload_type=WorkloadType.DATA_PREPROCESSING,
        description="I/O-heavy ingestion, schema validation, and feature scaling pipeline.",
        cpu_demand_cores=2.0,
        compute_units=210.0,
        memory_gb=8.0,
        input_size_mb=2400.0,
        priority=2,
        deadline_seconds=120.0,
    ),
    WorkloadTemplateOut(
        key="model_training",
        name="Ensemble Model Training",
        workload_type=WorkloadType.MODEL_TRAINING,
        description="Compute- and memory-intensive supervised training job with tight priority.",
        cpu_demand_cores=8.0,
        compute_units=960.0,
        memory_gb=32.0,
        input_size_mb=1850.0,
        priority=5,
        deadline_seconds=180.0,
    ),
    WorkloadTemplateOut(
        key="batch_inference",
        name="Batch Scoring Inference",
        workload_type=WorkloadType.BATCH_INFERENCE,
        description="Parallelized low-latency inference sweep over queued observation records.",
        cpu_demand_cores=2.0,
        compute_units=165.0,
        memory_gb=6.0,
        input_size_mb=640.0,
        priority=4,
        deadline_seconds=60.0,
    ),
    WorkloadTemplateOut(
        key="scientific_analysis",
        name="Orbital Trajectory Analysis",
        workload_type=WorkloadType.SCIENTIFIC_ANALYSIS,
        description="High-memory numerical integration and spectral decomposition job.",
        cpu_demand_cores=6.0,
        compute_units=680.0,
        memory_gb=48.0,
        input_size_mb=3200.0,
        priority=4,
        deadline_seconds=160.0,
    ),
]


DEFAULT_NODES: list[dict] = [
    {
        "id": "ORB-01",
        "name": "Helios-Compute-01",
        "node_class": "compute_optimized",
        "cpu_cores": 16,
        "cpu_speed_ghz": 3.8,
        "memory_gb": 64.0,
        "idle_power_watts": 85.0,
        "max_power_watts": 310.0,
        "network_bandwidth_gbps": 25.0,
        "orbit_ring": 1,
        "orbit_angle_deg": 20.0,
        "enabled": True,
    },
    {
        "id": "ORB-02",
        "name": "Vega-Compute-02",
        "node_class": "compute_optimized",
        "cpu_cores": 12,
        "cpu_speed_ghz": 3.6,
        "memory_gb": 48.0,
        "idle_power_watts": 74.0,
        "max_power_watts": 265.0,
        "network_bandwidth_gbps": 20.0,
        "orbit_ring": 1,
        "orbit_angle_deg": 200.0,
        "enabled": True,
    },
    {
        "id": "ORB-03",
        "name": "Aether-Memory-03",
        "node_class": "memory_optimized",
        "cpu_cores": 10,
        "cpu_speed_ghz": 3.0,
        "memory_gb": 128.0,
        "idle_power_watts": 82.0,
        "max_power_watts": 250.0,
        "network_bandwidth_gbps": 25.0,
        "orbit_ring": 2,
        "orbit_angle_deg": 65.0,
        "enabled": True,
    },
    {
        "id": "ORB-04",
        "name": "Lyra-Balanced-04",
        "node_class": "balanced",
        "cpu_cores": 8,
        "cpu_speed_ghz": 3.2,
        "memory_gb": 64.0,
        "idle_power_watts": 62.0,
        "max_power_watts": 210.0,
        "network_bandwidth_gbps": 10.0,
        "orbit_ring": 2,
        "orbit_angle_deg": 245.0,
        "enabled": True,
    },
    {
        "id": "ORB-05",
        "name": "Solis-Eco-05",
        "node_class": "eco_efficiency",
        "cpu_cores": 6,
        "cpu_speed_ghz": 2.8,
        "memory_gb": 32.0,
        "idle_power_watts": 38.0,
        "max_power_watts": 125.0,
        "network_bandwidth_gbps": 10.0,
        "orbit_ring": 3,
        "orbit_angle_deg": 125.0,
        "enabled": True,
    },
    {
        "id": "ORB-06",
        "name": "Nadir-Eco-06",
        "node_class": "eco_efficiency",
        "cpu_cores": 8,
        "cpu_speed_ghz": 2.9,
        "memory_gb": 48.0,
        "idle_power_watts": 42.0,
        "max_power_watts": 140.0,
        "network_bandwidth_gbps": 10.0,
        "orbit_ring": 3,
        "orbit_angle_deg": 305.0,
        "enabled": True,
    },
]


DEFAULT_WORKLOADS: list[dict] = [
    {
        "id": "WK-1001",
        "name": "Spectral Matrix Decomposition",
        "workload_type": "matrix_multiplication",
        "cpu_demand_cores": 6.0,
        "compute_units": 540.0,
        "memory_gb": 16.0,
        "input_size_mb": 720.0,
        "priority": 4,
        "deadline_seconds": 95.0,
    },
    {
        "id": "WK-1002",
        "name": "Sensor Stream Cleaning",
        "workload_type": "data_preprocessing",
        "cpu_demand_cores": 2.0,
        "compute_units": 195.0,
        "memory_gb": 8.0,
        "input_size_mb": 2650.0,
        "priority": 2,
        "deadline_seconds": 130.0,
    },
    {
        "id": "WK-1003",
        "name": "Gradient Boost Calibration",
        "workload_type": "model_training",
        "cpu_demand_cores": 8.0,
        "compute_units": 980.0,
        "memory_gb": 28.0,
        "input_size_mb": 1900.0,
        "priority": 5,
        "deadline_seconds": 190.0,
    },
    {
        "id": "WK-1004",
        "name": "Telemetry Window Scoring",
        "workload_type": "batch_inference",
        "cpu_demand_cores": 2.0,
        "compute_units": 145.0,
        "memory_gb": 6.0,
        "input_size_mb": 480.0,
        "priority": 4,
        "deadline_seconds": 55.0,
    },
    {
        "id": "WK-1005",
        "name": "Ephem-Grid Integration",
        "workload_type": "scientific_analysis",
        "cpu_demand_cores": 6.0,
        "compute_units": 720.0,
        "memory_gb": 54.0,
        "input_size_mb": 3400.0,
        "priority": 4,
        "deadline_seconds": 175.0,
    },
    {
        "id": "WK-1006",
        "name": "Block-Sparse MatMul Batch",
        "workload_type": "matrix_multiplication",
        "cpu_demand_cores": 4.0,
        "compute_units": 390.0,
        "memory_gb": 14.0,
        "input_size_mb": 610.0,
        "priority": 3,
        "deadline_seconds": 90.0,
    },
    {
        "id": "WK-1007",
        "name": "Parquet Partition Compaction",
        "workload_type": "data_preprocessing",
        "cpu_demand_cores": 3.0,
        "compute_units": 260.0,
        "memory_gb": 12.0,
        "input_size_mb": 3100.0,
        "priority": 2,
        "deadline_seconds": 140.0,
    },
    {
        "id": "WK-1008",
        "name": "Thermal Drift Classifier",
        "workload_type": "model_training",
        "cpu_demand_cores": 6.0,
        "compute_units": 790.0,
        "memory_gb": 24.0,
        "input_size_mb": 1450.0,
        "priority": 5,
        "deadline_seconds": 165.0,
    },
    {
        "id": "WK-1009",
        "name": "Anomaly Flag Inference",
        "workload_type": "batch_inference",
        "cpu_demand_cores": 1.5,
        "compute_units": 120.0,
        "memory_gb": 4.0,
        "input_size_mb": 380.0,
        "priority": 3,
        "deadline_seconds": 50.0,
    },
    {
        "id": "WK-1010",
        "name": "Atmospheric FFT Sweep",
        "workload_type": "scientific_analysis",
        "cpu_demand_cores": 4.0,
        "compute_units": 510.0,
        "memory_gb": 40.0,
        "input_size_mb": 2200.0,
        "priority": 3,
        "deadline_seconds": 145.0,
    },
    {
        "id": "WK-1011",
        "name": "Covariance Tensor Multiply",
        "workload_type": "matrix_multiplication",
        "cpu_demand_cores": 8.0,
        "compute_units": 610.0,
        "memory_gb": 20.0,
        "input_size_mb": 890.0,
        "priority": 4,
        "deadline_seconds": 110.0,
    },
    {
        "id": "WK-1012",
        "name": "Log Shard Deduplication",
        "workload_type": "data_preprocessing",
        "cpu_demand_cores": 2.0,
        "compute_units": 175.0,
        "memory_gb": 8.0,
        "input_size_mb": 1950.0,
        "priority": 1,
        "deadline_seconds": 150.0,
    },
]


def seed_initial_data(db: Session, force_reset: bool = False) -> None:
    """Populate initial cluster config, nodes, and demo workloads if empty."""
    config = db.get(ClusterConfigModel, 1)
    if config is None:
        config = ClusterConfigModel(id=1)
        db.add(config)

    if force_reset or db.query(ComputeNodeModel).count() == 0:
        if force_reset:
            db.query(ComputeNodeModel).delete()
        for item in DEFAULT_NODES:
            db.add(ComputeNodeModel(**item))

    if force_reset or db.query(WorkloadModel).count() == 0:
        if force_reset:
            db.query(WorkloadModel).delete()
        for item in DEFAULT_WORKLOADS:
            db.add(WorkloadModel(**item, status="pending", is_demo=True))

    db.commit()
