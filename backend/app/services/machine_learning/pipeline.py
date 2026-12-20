"""Machine learning training, evaluation, persistence, and inference pipeline for ORBIT.

Uses Scikit-learn pipelines with strict train/test separation before fitting any
preprocessor or estimator, compares against a baseline DummyRegressor, and saves
artifacts via joblib. All dataset records originate from the documented ORBIT
simulation physics (clearly labeled as synthetic training data).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy.orm import Session

from app.config import DATASETS_DIR, TRAINED_MODELS_DIR
from app.core.exceptions import ModelNotReadyError
from app.core.logging_config import logger
from app.models.db_models import MLModelArtifactModel
from app.schemas.domain import FeatureImportanceItem, MLModelStatusOut, MLTrainRequest
from app.services.simulation.physics import (
    SimNodeState,
    SimWorkload,
    simulate_execution_duration_s,
)
from app.utils.helpers import round_metric, short_id, utc_now


DATASET_PATH = DATASETS_DIR / "orbit_scheduling_dataset.csv"

NUMERIC_FEATURES = [
    "cpu_demand_cores",
    "compute_units",
    "memory_gb",
    "input_size_mb",
    "priority",
    "node_cpu_cores",
    "node_cpu_speed_ghz",
    "node_memory_gb",
    "available_memory_gb",
    "current_node_utilization_pct",
    "queued_tasks",
    "historical_avg_exec_s",
    "node_bandwidth_gbps",
]

CATEGORICAL_FEATURES = ["workload_type", "node_class"]

ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN = "execution_time_s"

FEATURE_LABELS: dict[str, str] = {
    "cpu_demand_cores": "CPU Demand (cores)",
    "compute_units": "Compute Units",
    "memory_gb": "Memory Demand (GB)",
    "input_size_mb": "Input Payload (MB)",
    "priority": "Priority Level",
    "node_cpu_cores": "Node CPU Capacity",
    "node_cpu_speed_ghz": "Node Clock (GHz)",
    "node_memory_gb": "Node RAM Capacity",
    "available_memory_gb": "Available Memory (GB)",
    "current_node_utilization_pct": "Current Utilization (%)",
    "queued_tasks": "Queued Task Depth",
    "historical_avg_exec_s": "Historical Exec Time (s)",
    "node_bandwidth_gbps": "Link Bandwidth (Gbps)",
    "workload_type": "Workload Type",
    "node_class": "Node Class",
}

NODE_CLASS_PROFILES: dict[str, dict[str, Any]] = {
    "compute_optimized": {"cores": [12, 16, 24, 32], "ghz": (3.4, 4.1), "mem": [48, 64, 96], "bw": [20, 25, 40], "idle": 80, "max": 300},
    "memory_optimized": {"cores": [8, 10, 12, 16], "ghz": (2.8, 3.3), "mem": [96, 128, 192, 256], "bw": [20, 25, 40], "idle": 82, "max": 255},
    "balanced": {"cores": [6, 8, 12, 16], "ghz": (3.0, 3.5), "mem": [32, 64, 96], "bw": [10, 20], "idle": 62, "max": 210},
    "eco_efficiency": {"cores": [4, 6, 8], "ghz": (2.4, 3.0), "mem": [16, 32, 48], "bw": [10, 15], "idle": 38, "max": 135},
}

WORKLOAD_PROFILES: dict[str, dict[str, tuple[float, float]]] = {
    "matrix_multiplication": {"cpu": (2.0, 12.0), "units": (200, 1000), "mem": (6, 42), "mb": (200, 1600)},
    "data_preprocessing": {"cpu": (1.0, 6.0), "units": (100, 520), "mem": (4, 28), "mb": (900, 5000)},
    "model_training": {"cpu": (4.0, 16.0), "units": (450, 1800), "mem": (16, 72), "mb": (600, 3800)},
    "batch_inference": {"cpu": (1.0, 4.0), "units": (60, 320), "mem": (2, 16), "mb": (120, 1200)},
    "scientific_analysis": {"cpu": (2.0, 10.0), "units": (300, 1250), "mem": (16, 96), "mb": (800, 4500)},
}


def generate_synthetic_dataset(
    num_samples: int = 1800,
    random_seed: int = 42,
    output_path: Path = DATASET_PATH,
) -> pd.DataFrame:
    """Generate a reproducible synthetic scheduling dataset grounded in ORBIT physics."""
    rng = np.random.default_rng(random_seed)
    workload_types = list(WORKLOAD_PROFILES.keys())
    node_classes = list(NODE_CLASS_PROFILES.keys())

    rows: list[dict[str, Any]] = []
    attempts = 0
    while len(rows) < num_samples and attempts < num_samples * 5:
        attempts += 1
        w_type = str(rng.choice(workload_types))
        n_class = str(rng.choice(node_classes))
        wp = WORKLOAD_PROFILES[w_type]
        np_prof = NODE_CLASS_PROFILES[n_class]

        node_cores = int(rng.choice(np_prof["cores"]))
        node_ghz = round(float(rng.uniform(*np_prof["ghz"])), 2)
        node_mem = float(rng.choice(np_prof["mem"]))
        node_bw = float(rng.choice(np_prof["bw"]))

        cpu_demand = round(float(rng.uniform(*wp["cpu"])), 1)
        mem_demand = round(float(rng.uniform(*wp["mem"])), 1)
        if cpu_demand > node_cores or mem_demand > node_mem:
            continue  # Keep only capacity-feasible training samples

        compute_units = round(float(rng.uniform(*wp["units"])), 1)
        input_size_mb = round(float(rng.uniform(*wp["mb"])), 1)
        priority = int(rng.integers(1, 6))
        util_pct = round(float(rng.uniform(0.0, 88.0)), 2)
        avail_mem = round(max(1.0, node_mem * (1.0 - util_pct / 130.0)), 2)
        queued_tasks = int(rng.integers(0, 6))

        node = SimNodeState(
            id=f"SYN-N-{len(rows)}",
            name=f"Synthetic-{n_class}",
            node_class=n_class,
            cpu_cores=node_cores,
            cpu_speed_ghz=node_ghz,
            memory_gb=node_mem,
            idle_power_watts=float(np_prof["idle"]),
            max_power_watts=float(np_prof["max"]),
            network_bandwidth_gbps=node_bw,
            enabled=True,
        )
        workload = SimWorkload(
            id=f"SYN-W-{len(rows)}",
            name=f"Synthetic-{w_type}",
            workload_type=w_type,
            cpu_demand_cores=cpu_demand,
            compute_units=compute_units,
            memory_gb=mem_demand,
            input_size_mb=input_size_mb,
            priority=priority,
            deadline_seconds=240.0,
        )

        true_exec_s, _ = simulate_execution_duration_s(
            workload=workload,
            node=node,
            queued_tasks=queued_tasks,
            current_mem_used_pct=util_pct,
            network_latency_ms=4.5,
            seed=random_seed + len(rows),
            apply_jitter=True,
        )
        # Historical average observed on the node with modest realistic noise
        hist_avg_exec_s = round(max(0.5, true_exec_s * float(rng.uniform(0.75, 1.25))), 3)

        rows.append(
            {
                "cpu_demand_cores": cpu_demand,
                "compute_units": compute_units,
                "memory_gb": mem_demand,
                "input_size_mb": input_size_mb,
                "priority": priority,
                "node_cpu_cores": node_cores,
                "node_cpu_speed_ghz": node_ghz,
                "node_memory_gb": node_mem,
                "available_memory_gb": avail_mem,
                "current_node_utilization_pct": util_pct,
                "queued_tasks": queued_tasks,
                "historical_avg_exec_s": hist_avg_exec_s,
                "node_bandwidth_gbps": node_bw,
                "workload_type": w_type,
                "node_class": n_class,
                TARGET_COLUMN: round(true_exec_s, 4),
            }
        )

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    logger.info("Generated synthetic ML dataset (%d rows) at %s", len(df), output_path)
    return df


def _build_estimator(algorithm: str, random_seed: int):
    if algorithm == "random_forest":
        return RandomForestRegressor(
            n_estimators=160,
            max_depth=14,
            min_samples_leaf=2,
            random_state=random_seed,
            n_jobs=-1,
        )
    if algorithm == "gradient_boosting":
        return GradientBoostingRegressor(
            n_estimators=180,
            learning_rate=0.07,
            max_depth=4,
            random_state=random_seed,
        )
    if algorithm == "ridge":
        return Ridge(alpha=1.0, random_state=random_seed)
    raise ValueError(f"Unsupported algorithm: {algorithm}")


def _compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = mean_absolute_error(y_true, y_pred)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = r2_score(y_true, y_pred)
    denom = np.where(np.abs(y_true) < 1e-6, 1e-6, np.abs(y_true))
    mape = float(np.mean(np.abs((y_true - y_pred) / denom)) * 100.0)
    return {
        "mae_s": round_metric(mae, 4),
        "rmse_s": round_metric(rmse, 4),
        "r2": round_metric(r2, 4),
        "mape_pct": round_metric(mape, 2),
    }


def _extract_feature_importance(pipeline: Pipeline) -> list[dict[str, Any]]:
    preprocessor: ColumnTransformer = pipeline.named_steps["preprocessor"]
    regressor = pipeline.named_steps["regressor"]
    raw_names = preprocessor.get_feature_names_out()

    if hasattr(regressor, "feature_importances_"):
        weights = np.abs(np.asarray(regressor.feature_importances_, dtype=float))
    elif hasattr(regressor, "coef_"):
        weights = np.abs(np.asarray(regressor.coef_, dtype=float))
    else:
        return []

    grouped: dict[str, float] = {}
    for name, value in zip(raw_names, weights):
        clean = name.replace("num__", "").replace("cat__", "")
        # Aggregate one-hot columns back to base feature name
        base_feature = clean
        for cat in CATEGORICAL_FEATURES:
            if clean.startswith(f"{cat}_"):
                base_feature = cat
                break
        grouped[base_feature] = grouped.get(base_feature, 0.0) + float(value)

    total = sum(grouped.values()) or 1.0
    items = [
        {
            "feature": key,
            "label": FEATURE_LABELS.get(key, key),
            "importance": round_metric(val / total, 4),
        }
        for key, val in sorted(grouped.items(), key=lambda kv: kv[1], reverse=True)
    ]
    return items


@dataclass
class LoadedMLPredictor:
    """Wrapper around a persisted Scikit-learn pipeline conforming to MLPredictorProtocol."""

    model_id: str
    algorithm: str
    pipeline: Pipeline

    def predict_execution_time(
        self,
        workload: SimWorkload,
        node: SimNodeState,
        current_node_utilization_pct: float,
        queued_tasks: int,
        historical_avg_exec_s: float,
    ) -> float:
        available_memory_gb = max(0.0, node.memory_gb * (1.0 - current_node_utilization_pct / 100.0))
        frame = pd.DataFrame(
            [
                {
                    "cpu_demand_cores": workload.cpu_demand_cores,
                    "compute_units": workload.compute_units,
                    "memory_gb": workload.memory_gb,
                    "input_size_mb": workload.input_size_mb,
                    "priority": workload.priority,
                    "node_cpu_cores": node.cpu_cores,
                    "node_cpu_speed_ghz": node.cpu_speed_ghz,
                    "node_memory_gb": node.memory_gb,
                    "available_memory_gb": available_memory_gb,
                    "current_node_utilization_pct": current_node_utilization_pct,
                    "queued_tasks": queued_tasks,
                    "historical_avg_exec_s": historical_avg_exec_s,
                    "node_bandwidth_gbps": node.network_bandwidth_gbps,
                    "workload_type": workload.workload_type,
                    "node_class": node.node_class,
                }
            ]
        )
        pred = float(self.pipeline.predict(frame[ALL_FEATURES])[0])
        return max(0.25, pred)


# Lightweight process-level cache so repeated scheduling steps don't hit disk
_cached_predictor: LoadedMLPredictor | None = None


def train_and_persist_model(db: Session, request: MLTrainRequest) -> MLModelStatusOut:
    """Generate/load dataset, split strictly, train model + baseline, evaluate, and persist."""
    global _cached_predictor

    if request.regenerate_dataset or not DATASET_PATH.exists():
        df = generate_synthetic_dataset(
            num_samples=request.num_samples,
            random_seed=request.random_seed,
            output_path=DATASET_PATH,
        )
    else:
        df = pd.read_csv(DATASET_PATH)

    X = df[ALL_FEATURES]
    y = df[TARGET_COLUMN].to_numpy(dtype=float)

    # Strict train/test split BEFORE fitting preprocessors or models
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=request.test_size,
        random_state=request.random_seed,
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )

    estimator = _build_estimator(request.algorithm, request.random_seed)
    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("regressor", estimator),
        ]
    )
    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    model_metrics = _compute_regression_metrics(y_test, y_pred)

    # Baseline comparison: Dummy mean predictor fitted strictly on training target
    baseline = DummyRegressor(strategy="mean")
    baseline.fit(X_train, y_train)
    baseline_pred = baseline.predict(X_test)
    baseline_metrics = _compute_regression_metrics(y_test, baseline_pred)

    feature_importance = _extract_feature_importance(pipeline)

    model_id = short_id("ml")
    artifact_file = TRAINED_MODELS_DIR / f"orbit_{request.algorithm}_{model_id}.joblib"
    joblib.dump(pipeline, artifact_file)

    # Deactivate prior models in DB
    db.query(MLModelArtifactModel).update({"is_active": False})
    model_name = {
        "random_forest": "ORBIT Random Forest Scheduler Regressor",
        "gradient_boosting": "ORBIT Gradient Boosting Scheduler Regressor",
        "ridge": "ORBIT Ridge Linear Baseline Regressor",
    }[request.algorithm]

    record = MLModelArtifactModel(
        id=model_id,
        model_name=model_name,
        algorithm=request.algorithm,
        target=TARGET_COLUMN,
        dataset_rows=len(df),
        train_rows=len(X_train),
        test_rows=len(X_test),
        random_seed=request.random_seed,
        artifact_path=str(artifact_file),
        metrics=model_metrics,
        baseline_metrics=baseline_metrics,
        feature_importance=feature_importance,
        feature_columns=ALL_FEATURES,
        is_active=True,
        created_at=utc_now(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    _cached_predictor = LoadedMLPredictor(model_id=model_id, algorithm=request.algorithm, pipeline=pipeline)
    logger.info(
        "Trained %s (%s): R²=%.4f RMSE=%.4fs MAE=%.4fs (baseline RMSE=%.4fs)",
        model_id,
        request.algorithm,
        model_metrics["r2"],
        model_metrics["rmse_s"],
        model_metrics["mae_s"],
        baseline_metrics["rmse_s"],
    )
    return _record_to_status(record)


def _record_to_status(record: MLModelArtifactModel) -> MLModelStatusOut:
    mae_base = record.baseline_metrics.get("mae_s", 0.0) or 1e-9
    rmse_base = record.baseline_metrics.get("rmse_s", 0.0) or 1e-9
    mae_model = record.metrics.get("mae_s", 0.0)
    rmse_model = record.metrics.get("rmse_s", 0.0)

    improvements = {
        "mae_reduction_pct": round_metric(((mae_base - mae_model) / mae_base) * 100.0, 2),
        "rmse_reduction_pct": round_metric(((rmse_base - rmse_model) / rmse_base) * 100.0, 2),
        "r2_delta": round_metric(record.metrics.get("r2", 0.0) - record.baseline_metrics.get("r2", 0.0), 4),
    }

    return MLModelStatusOut(
        trained=True,
        model_id=record.id,
        model_name=record.model_name,
        algorithm=record.algorithm,
        target=record.target,
        dataset_rows=record.dataset_rows,
        train_rows=record.train_rows,
        test_rows=record.test_rows,
        random_seed=record.random_seed,
        metrics=record.metrics,
        baseline_metrics=record.baseline_metrics,
        improvement_vs_baseline=improvements,
        feature_importance=[FeatureImportanceItem(**item) for item in record.feature_importance],
        feature_columns=record.feature_columns,
        dataset_path=str(DATASET_PATH.name),
        trained_at=record.created_at,
        note=(
            "Metrics are computed on a strictly held-out test split of the documented "
            "synthetic ORBIT dataset generated from simulation physics."
        ),
    )


def get_active_model_status(db: Session) -> MLModelStatusOut:
    record = (
        db.query(MLModelArtifactModel)
        .filter(MLModelArtifactModel.is_active.is_(True))
        .order_by(MLModelArtifactModel.created_at.desc())
        .first()
    )
    if record is None:
        return MLModelStatusOut(
            trained=False,
            note="No ML scheduler model has been trained yet. Trigger training to enable ML Intelligent Scheduling.",
        )
    return _record_to_status(record)


def load_active_predictor(db: Session, required: bool = False) -> LoadedMLPredictor | None:
    global _cached_predictor
    record = (
        db.query(MLModelArtifactModel)
        .filter(MLModelArtifactModel.is_active.is_(True))
        .order_by(MLModelArtifactModel.created_at.desc())
        .first()
    )
    if record is None:
        if required:
            raise ModelNotReadyError()
        return None

    if _cached_predictor is not None and _cached_predictor.model_id == record.id:
        return _cached_predictor

    artifact_path = Path(record.artifact_path)
    if not artifact_path.exists():
        if required:
            raise ModelNotReadyError(f"Saved model artifact missing at {artifact_path.name}. Please retrain.")
        return None

    pipeline: Pipeline = joblib.load(artifact_path)
    _cached_predictor = LoadedMLPredictor(model_id=record.id, algorithm=record.algorithm, pipeline=pipeline)
    return _cached_predictor
