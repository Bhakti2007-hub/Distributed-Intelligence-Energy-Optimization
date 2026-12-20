# Machine Learning Methodology

## Problem Formulation

ORBIT frames scheduling intelligence as a **supervised regression task**: predict simulated workload execution time (`execution_time_s`) for a given `(workload, node, runtime state)` pair. The scheduler combines these predictions with queue finish time, deadline slack, balance penalties, and estimated active energy to choose a suitable eligible node.

## Dataset Generation

Because physical cluster traces are not bundled, ORBIT generates a reproducible synthetic dataset saved to `backend/datasets/orbit_scheduling_dataset.csv` using the **exact same equations** in `backend/app/services/simulation/physics.py` as the runtime simulator. Only capacity-feasible pairs (`cpu_demand <= node_cpu_cores` and `memory_gb <= node_memory_gb`) are kept.

### Input Features (15 total)

**Numeric features (13)** — standardized with `StandardScaler`:
- `cpu_demand_cores`, `compute_units`, `memory_gb`, `input_size_mb`, `priority`
- `node_cpu_cores`, `node_cpu_speed_ghz`, `node_memory_gb`, `available_memory_gb`
- `current_node_utilization_pct`, `queued_tasks`, `historical_avg_exec_s`, `node_bandwidth_gbps`

**Categorical features (2)** — encoded with `OneHotEncoder(handle_unknown="ignore")`:
- `workload_type` (`matrix_multiplication`, `data_preprocessing`, `model_training`, `batch_inference`, `scientific_analysis`)
- `node_class` (`compute_optimized`, `memory_optimized`, `balanced`, `eco_efficiency`)

## Leakage Prevention

1. `train_test_split(X, y, test_size=..., random_state=seed)` runs **before** fitting any scaler, encoder, baseline, or regressor.
2. The `ColumnTransformer` lives inside a Scikit-learn `Pipeline`, so transformations are fit exclusively on `X_train` and applied read-only to `X_test`.
3. All displayed metrics (`MAE`, `RMSE`, `R²`, `MAPE`) are computed strictly on the held-out `X_test` / `y_test` split.

## Baseline Comparison

Every training run fits a `DummyRegressor(strategy="mean")` baseline on `y_train` and evaluates it on `y_test`. The API reports actual `mae_reduction_pct`, `rmse_reduction_pct`, and `r2_delta` relative to this baseline.

## Supported Algorithms

- **Random Forest** (`RandomForestRegressor`, default)
- **Gradient Boosting** (`GradientBoostingRegressor`)
- **Ridge Regression** (`Ridge`)

## Model Persistence & Inference

Trained pipelines are serialized with `joblib` to `backend/trained_models/`, indexed in the `ml_model_artifacts` SQL table, and cached in memory for low-latency scheduling queries.
