"""SQLAlchemy ORM models for ORBIT."""

from __future__ import annotations

from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.utils.helpers import utc_now


class ClusterConfigModel(Base):
    __tablename__ = "cluster_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="ORBIT Primary Constellation")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="Simulated heterogeneous compute cluster for scheduling & energy experiments.")
    active_strategy: Mapped[str] = mapped_column(String(40), nullable=False, default="least_loaded")
    default_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    network_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=4.5)
    pue_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.25)
    grid_carbon_g_per_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=400.0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ComputeNodeModel(Base):
    __tablename__ = "compute_nodes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    node_class: Mapped[str] = mapped_column(String(40), nullable=False, default="balanced")
    cpu_cores: Mapped[int] = mapped_column(Integer, nullable=False)
    cpu_speed_ghz: Mapped[float] = mapped_column(Float, nullable=False, default=3.2)
    memory_gb: Mapped[float] = mapped_column(Float, nullable=False)
    idle_power_watts: Mapped[float] = mapped_column(Float, nullable=False, default=65.0)
    max_power_watts: Mapped[float] = mapped_column(Float, nullable=False, default=220.0)
    network_bandwidth_gbps: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    orbit_ring: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    orbit_angle_deg: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="idle")
    current_cpu_utilization: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    current_memory_utilization: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    assigned_workload_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class WorkloadModel(Base):
    __tablename__ = "workloads"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    workload_type: Mapped[str] = mapped_column(String(50), nullable=False)
    cpu_demand_cores: Mapped[float] = mapped_column(Float, nullable=False)
    compute_units: Mapped[float] = mapped_column(Float, nullable=False)
    memory_gb: Mapped[float] = mapped_column(Float, nullable=False)
    input_size_mb: Mapped[float] = mapped_column(Float, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=3)  # 1 (low) to 5 (critical)
    deadline_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=120.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    assigned_node_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("compute_nodes.id", ondelete="SET NULL"), nullable=True)
    estimated_exec_time_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_energy_wh: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ExperimentRunModel(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    strategy: Mapped[str] = mapped_column(String(40), nullable=False)
    execution_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="simulation")
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    node_count: Mapped[int] = mapped_column(Integer, nullable=False)
    workload_count: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_count: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_execution_time_s: Mapped[float] = mapped_column(Float, nullable=False)
    makespan_s: Mapped[float] = mapped_column(Float, nullable=False)
    avg_execution_time_s: Mapped[float] = mapped_column(Float, nullable=False)
    avg_cpu_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    avg_memory_utilization: Mapped[float] = mapped_column(Float, nullable=False)
    load_imbalance_index: Mapped[float] = mapped_column(Float, nullable=False)
    total_energy_wh: Mapped[float] = mapped_column(Float, nullable=False)
    energy_per_workload_wh: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_co2_g: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deadline_met_rate: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    config_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    metrics_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    comparison_snapshot: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    assignments: Mapped[list[SimulationExecutionModel]] = relationship(
        "SimulationExecutionModel",
        back_populates="experiment",
        cascade="all, delete-orphan",
    )


class SimulationExecutionModel(Base):
    __tablename__ = "simulation_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_id: Mapped[str] = mapped_column(String(36), ForeignKey("experiment_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    workload_id: Mapped[str] = mapped_column(String(32), nullable=False)
    workload_name: Mapped[str] = mapped_column(String(140), nullable=False)
    workload_type: Mapped[str] = mapped_column(String(50), nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    start_time_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    execution_time_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    end_time_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    transfer_time_s: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_energy_wh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    deadline_met: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")

    experiment: Mapped[ExperimentRunModel] = relationship("ExperimentRunModel", back_populates="assignments")


class MLModelArtifactModel(Base):
    __tablename__ = "ml_model_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    target: Mapped[str] = mapped_column(String(60), nullable=False, default="execution_time_s")
    dataset_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    train_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    test_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    artifact_path: Mapped[str] = mapped_column(String(260), nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    baseline_metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    feature_importance: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    feature_columns: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
