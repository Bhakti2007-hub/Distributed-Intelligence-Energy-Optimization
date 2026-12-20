"""Pydantic v2 request and response schemas for ORBIT."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class SchedulingStrategy(str, Enum):
    ROUND_ROBIN = "round_robin"
    FCFS = "fcfs"
    LEAST_LOADED = "least_loaded"
    ML_INTELLIGENT = "ml_intelligent"


class WorkloadType(str, Enum):
    MATRIX_MULTIPLICATION = "matrix_multiplication"
    DATA_PREPROCESSING = "data_preprocessing"
    MODEL_TRAINING = "model_training"
    BATCH_INFERENCE = "batch_inference"
    SCIENTIFIC_ANALYSIS = "scientific_analysis"


class NodeClass(str, Enum):
    COMPUTE_OPTIMIZED = "compute_optimized"
    MEMORY_OPTIMIZED = "memory_optimized"
    BALANCED = "balanced"
    ECO_EFFICIENCY = "eco_efficiency"


class WorkloadStatus(str, Enum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    UNASSIGNABLE = "unassignable"


class ClusterConfigBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    active_strategy: SchedulingStrategy = SchedulingStrategy.LEAST_LOADED
    default_seed: int = Field(default=42, ge=0, le=999_999)
    network_latency_ms: float = Field(default=4.5, ge=0.1, le=500.0)
    pue_factor: float = Field(default=1.25, ge=1.0, le=3.0)
    grid_carbon_g_per_kwh: float = Field(default=400.0, ge=0.0, le=1200.0)


class ClusterConfigUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    active_strategy: SchedulingStrategy | None = None
    default_seed: int | None = Field(default=None, ge=0, le=999_999)
    network_latency_ms: float | None = Field(default=None, ge=0.1, le=500.0)
    pue_factor: float | None = Field(default=None, ge=1.0, le=3.0)
    grid_carbon_g_per_kwh: float | None = Field(default=None, ge=0.0, le=1200.0)


class ClusterConfigOut(ClusterConfigBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    updated_at: datetime


class NodeCreate(BaseModel):
    id: str | None = Field(default=None, min_length=2, max_length=32, pattern=r"^[A-Za-z0-9\-_]+$")
    name: str = Field(..., min_length=2, max_length=100)
    node_class: NodeClass = NodeClass.BALANCED
    cpu_cores: int = Field(..., ge=1, le=256)
    cpu_speed_ghz: float = Field(default=3.2, ge=0.8, le=6.0)
    memory_gb: float = Field(..., ge=1.0, le=2048.0)
    idle_power_watts: float = Field(default=65.0, ge=5.0, le=1000.0)
    max_power_watts: float = Field(default=220.0, ge=15.0, le=3000.0)
    network_bandwidth_gbps: float = Field(default=10.0, ge=0.5, le=400.0)
    orbit_ring: int = Field(default=1, ge=1, le=3)
    orbit_angle_deg: float = Field(default=0.0, ge=0.0, le=360.0)
    enabled: bool = True


class NodeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    node_class: NodeClass | None = None
    cpu_cores: int | None = Field(default=None, ge=1, le=256)
    cpu_speed_ghz: float | None = Field(default=None, ge=0.8, le=6.0)
    memory_gb: float | None = Field(default=None, ge=1.0, le=2048.0)
    idle_power_watts: float | None = Field(default=None, ge=5.0, le=1000.0)
    max_power_watts: float | None = Field(default=None, ge=15.0, le=3000.0)
    network_bandwidth_gbps: float | None = Field(default=None, ge=0.5, le=400.0)
    orbit_ring: int | None = Field(default=None, ge=1, le=3)
    orbit_angle_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    enabled: bool | None = None


class NodeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    node_class: str
    cpu_cores: int
    cpu_speed_ghz: float
    memory_gb: float
    idle_power_watts: float
    max_power_watts: float
    network_bandwidth_gbps: float
    orbit_ring: int
    orbit_angle_deg: float
    enabled: bool
    status: str
    current_cpu_utilization: float
    current_memory_utilization: float
    assigned_workload_count: int
    created_at: datetime
    updated_at: datetime


class WorkloadCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=140)
    workload_type: WorkloadType
    cpu_demand_cores: float = Field(..., gt=0.1, le=128.0)
    compute_units: float = Field(..., gt=1.0, le=100_000.0)
    memory_gb: float = Field(..., gt=0.1, le=1024.0)
    input_size_mb: float = Field(..., ge=1.0, le=500_000.0)
    priority: int = Field(default=3, ge=1, le=5)
    deadline_seconds: float = Field(default=120.0, gt=0.5, le=86_400.0)


class WorkloadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    workload_type: str
    cpu_demand_cores: float
    compute_units: float
    memory_gb: float
    input_size_mb: float
    priority: int
    deadline_seconds: float
    status: str
    assigned_node_id: str | None
    estimated_exec_time_s: float | None
    estimated_energy_wh: float | None
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class WorkloadTemplateOut(BaseModel):
    key: str
    name: str
    workload_type: WorkloadType
    description: str
    cpu_demand_cores: float
    compute_units: float
    memory_gb: float
    input_size_mb: float
    priority: int
    deadline_seconds: float


class CSVImportResult(BaseModel):
    imported_count: int
    rejected_count: int
    imported_workloads: list[WorkloadOut]
    errors: list[dict[str, Any]]


class AssignmentOut(BaseModel):
    workload_id: str
    workload_name: str
    workload_type: str
    priority: int
    cpu_demand_cores: float
    memory_gb: float
    node_id: str | None
    node_name: str | None = None
    status: str
    start_time_s: float
    execution_time_s: float
    transfer_time_s: float
    end_time_s: float
    estimated_energy_wh: float
    deadline_met: bool
    reason: str


class NodeSimulationMetrics(BaseModel):
    node_id: str
    node_name: str
    node_class: str
    enabled: bool
    cpu_cores: int
    memory_gb: float
    assigned_workloads: int
    busy_time_s: float
    idle_time_s: float
    cpu_utilization_pct: float
    memory_utilization_pct: float
    peak_memory_gb: float
    active_energy_wh: float
    idle_energy_wh: float
    total_energy_wh: float
    avg_power_watts: float


class EnergySummary(BaseModel):
    methodology: str
    is_simulated_estimate: bool = True
    disclaimer: str
    active_energy_wh: float
    idle_energy_wh: float
    it_energy_wh: float
    pue_overhead_wh: float
    total_energy_wh: float
    energy_per_workload_wh: float
    estimated_co2_g: float
    pue_factor: float
    grid_carbon_g_per_kwh: float
    assumptions: list[str]


class SimulationRequest(BaseModel):
    strategy: SchedulingStrategy = SchedulingStrategy.LEAST_LOADED
    seed: int | None = Field(default=None, ge=0, le=999_999)
    workload_ids: list[str] | None = None
    persist_experiment: bool = True
    update_live_state: bool = True
    experiment_name: str | None = Field(default=None, max_length=160)
    description: str = Field(default="", max_length=500)
    use_dask: bool = False


class SimulationResultOut(BaseModel):
    experiment_id: str | None
    name: str
    strategy: SchedulingStrategy
    strategy_label: str
    execution_mode: str
    is_simulated: bool = True
    seed: int
    timestamp: datetime
    node_count: int
    enabled_node_count: int
    workload_count: int
    completed_count: int
    unassignable_count: int
    total_execution_time_s: float
    makespan_s: float
    avg_execution_time_s: float
    avg_cpu_utilization_pct: float
    avg_memory_utilization_pct: float
    load_imbalance_index: float
    deadline_met_rate: float
    energy: EnergySummary
    node_metrics: list[NodeSimulationMetrics]
    assignments: list[AssignmentOut]
    assumptions: list[str]
    dask_status: dict[str, Any] | None = None


class CompareRequest(BaseModel):
    strategies: list[SchedulingStrategy] = Field(
        default_factory=lambda: [
            SchedulingStrategy.ROUND_ROBIN,
            SchedulingStrategy.FCFS,
            SchedulingStrategy.LEAST_LOADED,
            SchedulingStrategy.ML_INTELLIGENT,
        ]
    )
    seed: int | None = Field(default=None, ge=0, le=999_999)
    workload_ids: list[str] | None = None
    persist_experiment: bool = False
    experiment_name: str | None = Field(default=None, max_length=160)


class StrategyComparisonRow(BaseModel):
    strategy: SchedulingStrategy
    strategy_label: str
    completed_count: int
    unassignable_count: int
    total_execution_time_s: float
    makespan_s: float
    avg_execution_time_s: float
    avg_cpu_utilization_pct: float
    avg_memory_utilization_pct: float
    load_imbalance_index: float
    total_energy_wh: float
    energy_per_workload_wh: float
    estimated_co2_g: float
    deadline_met_rate: float
    available: bool = True
    note: str = ""


class CompareResponse(BaseModel):
    seed: int
    workload_count: int
    enabled_node_count: int
    is_simulated: bool = True
    baseline_strategy: SchedulingStrategy
    best_makespan_strategy: SchedulingStrategy | None
    best_energy_strategy: SchedulingStrategy | None
    best_balance_strategy: SchedulingStrategy | None
    rows: list[StrategyComparisonRow]
    details: dict[str, SimulationResultOut]


class MultiRunRequest(BaseModel):
    runs: int = Field(default=5, ge=2, le=20)
    base_seed: int = Field(default=42, ge=0, le=999_999)
    strategies: list[SchedulingStrategy] = Field(
        default_factory=lambda: [
            SchedulingStrategy.ROUND_ROBIN,
            SchedulingStrategy.FCFS,
            SchedulingStrategy.LEAST_LOADED,
            SchedulingStrategy.ML_INTELLIGENT,
        ]
    )


class MultiRunPoint(BaseModel):
    run_index: int
    seed: int
    strategy: SchedulingStrategy
    strategy_label: str
    makespan_s: float
    total_energy_wh: float
    load_imbalance_index: float
    avg_cpu_utilization_pct: float


class MLTrainRequest(BaseModel):
    num_samples: int = Field(default=1800, ge=200, le=20_000)
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    random_seed: int = Field(default=42, ge=0, le=999_999)
    algorithm: str = Field(default="random_forest", pattern=r"^(random_forest|gradient_boosting|ridge)$")
    regenerate_dataset: bool = True


class FeatureImportanceItem(BaseModel):
    feature: str
    label: str
    importance: float


class MLModelStatusOut(BaseModel):
    trained: bool
    model_id: str | None = None
    model_name: str | None = None
    algorithm: str | None = None
    target: str = "execution_time_s"
    dataset_rows: int = 0
    train_rows: int = 0
    test_rows: int = 0
    random_seed: int = 42
    metrics: dict[str, float] = Field(default_factory=dict)
    baseline_metrics: dict[str, float] = Field(default_factory=dict)
    improvement_vs_baseline: dict[str, float] = Field(default_factory=dict)
    feature_importance: list[FeatureImportanceItem] = Field(default_factory=list)
    feature_columns: list[str] = Field(default_factory=list)
    dataset_path: str | None = None
    trained_at: datetime | None = None
    note: str = ""


class MLPredictRequest(BaseModel):
    workload_id: str | None = None
    cpu_demand_cores: float = Field(default=4.0, gt=0.1, le=128.0)
    compute_units: float = Field(default=320.0, gt=1.0, le=100_000.0)
    memory_gb: float = Field(default=16.0, gt=0.1, le=1024.0)
    input_size_mb: float = Field(default=512.0, ge=1.0, le=500_000.0)
    priority: int = Field(default=3, ge=1, le=5)
    workload_type: WorkloadType = WorkloadType.MATRIX_MULTIPLICATION
    deadline_seconds: float = Field(default=120.0, gt=0.5, le=86_400.0)


class MLPredictionItem(BaseModel):
    node_id: str
    node_name: str
    eligible: bool
    ineligible_reason: str = ""
    predicted_exec_time_s: float | None
    predicted_energy_wh: float | None
    score: float | None
    recommended: bool = False


class MLPredictResponse(BaseModel):
    model_id: str
    algorithm: str
    recommended_node_id: str | None
    is_simulated_estimate: bool = True
    predictions: list[MLPredictionItem]


class ExperimentSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    strategy: str
    execution_mode: str
    seed: int
    node_count: int
    workload_count: int
    completed_count: int
    failed_count: int
    total_execution_time_s: float
    makespan_s: float
    avg_execution_time_s: float
    avg_cpu_utilization: float
    avg_memory_utilization: float
    load_imbalance_index: float
    total_energy_wh: float
    energy_per_workload_wh: float
    estimated_co2_g: float
    deadline_met_rate: float
    created_at: datetime


class ExperimentDetailOut(ExperimentSummaryOut):
    config_snapshot: dict[str, Any]
    metrics_snapshot: dict[str, Any]
    comparison_snapshot: list[dict[str, Any]] | None
    assignments: list[dict[str, Any]]


class ExperimentSaveRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=500)
    strategy: SchedulingStrategy = SchedulingStrategy.LEAST_LOADED
    seed: int | None = Field(default=None, ge=0, le=999_999)
    include_comparison: bool = True


class MissionControlOverview(BaseModel):
    cluster: ClusterConfigOut
    cluster_status: str
    data_source_label: str
    total_nodes: int
    active_nodes: int
    disabled_nodes: int
    total_cpu_cores: int
    available_cpu_cores: float
    total_memory_gb: float
    available_memory_gb: float
    pending_workloads: int
    completed_workloads: int
    unassignable_workloads: int
    total_workloads: int
    avg_execution_time_s: float
    total_estimated_energy_wh: float
    latest_makespan_s: float
    latest_load_imbalance: float
    ml_model_ready: bool
    ml_r2_score: float | None
    dask_enabled: bool
    dask_available: bool
    latest_experiment: ExperimentSummaryOut | None
    recent_experiments: list[ExperimentSummaryOut]
    nodes: list[NodeOut]
