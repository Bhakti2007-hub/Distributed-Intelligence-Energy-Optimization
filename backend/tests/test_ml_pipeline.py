"""Tests for ML dataset generation, strict split, training, baseline comparison, and prediction."""

from __future__ import annotations

from pathlib import Path

from app.schemas.domain import MLTrainRequest, SchedulingStrategy
from app.services.machine_learning.pipeline import (
    generate_synthetic_dataset,
    load_active_predictor,
    train_and_persist_model,
)
from app.services.simulation.engine import run_simulation
from app.services.simulation.physics import SimNodeState, SimWorkload


def test_dataset_generation_and_schema(tmp_path: Path):
    out_csv = tmp_path / "sample_dataset.csv"
    df = generate_synthetic_dataset(num_samples=250, random_seed=7, output_path=out_csv)
    assert out_csv.exists()
    assert len(df) == 250
    assert "execution_time_s" in df.columns
    assert (df["execution_time_s"] > 0).all()
    assert (df["cpu_demand_cores"] <= df["node_cpu_cores"]).all()
    assert (df["memory_gb"] <= df["node_memory_gb"]).all()


def test_ml_training_beats_baseline_and_integrates_with_scheduler(test_db_session):
    status = train_and_persist_model(
        test_db_session,
        MLTrainRequest(
            num_samples=500,
            test_size=0.2,
            random_seed=42,
            algorithm="random_forest",
            regenerate_dataset=True,
        ),
    )
    assert status.trained is True
    assert status.train_rows + status.test_rows == status.dataset_rows
    assert status.test_rows == int(status.dataset_rows * 0.2)
    # Real held-out test metrics must beat mean-baseline DummyRegressor
    assert status.metrics["rmse_s"] < status.baseline_metrics["rmse_s"]
    assert status.metrics["mae_s"] < status.baseline_metrics["mae_s"]
    assert status.metrics["r2"] > 0.70
    assert len(status.feature_importance) > 0

    predictor = load_active_predictor(test_db_session, required=True)
    assert predictor is not None

    nodes = [
        SimNodeState("N1", "Compute-1", "compute_optimized", 16, 3.8, 64.0, 80.0, 300.0, 25.0, True),
        SimNodeState("N2", "Eco-2", "eco_efficiency", 6, 2.8, 32.0, 38.0, 125.0, 10.0, True),
    ]
    workloads = [
        SimWorkload("W1", "Train", "model_training", 8.0, 700.0, 24.0, 1200.0, 5, 180.0),
        SimWorkload("W2", "Infer", "batch_inference", 2.0, 120.0, 4.0, 300.0, 3, 60.0),
    ]
    sim_result = run_simulation(
        nodes=nodes,
        workloads=workloads,
        strategy=SchedulingStrategy.ML_INTELLIGENT,
        seed=42,
        ml_predictor=predictor,
    )
    assert sim_result.completed_count == 2
    assert sim_result.unassignable_count == 0
    assert sim_result.energy.total_energy_wh > 0
