# System Architecture

ORBIT separates presentation, API transport, domain orchestration, deterministic simulation physics, ML modeling, and persistence into clear layers.

## Architectural Layers

1. **Frontend (`frontend/src/`)**
   - Built with React 18, TypeScript, Vite, Tailwind CSS v4, Recharts, and Framer Motion.
   - Communicates exclusively with FastAPI over JSON REST endpoints (`/api/*`) plus binary file downloads for CSV/PDF reports.
   - Renders the interactive **OrbitalClusterCanvas** using SVG concentric rings, quadratic Bézier trajectories, utilization arc gauges, and SMIL packet motion.

2. **API Layer (`backend/app/api/routes.py`)**
   - Validates all inputs with Pydantic v2 schemas.
   - Maps domain exceptions (`NotFoundError`, `ConflictError`, `ValidationDomainError`, `ModelNotReadyError`) to structured JSON error envelopes.
   - Exposes OpenAPI/Swagger docs at `/docs`.

3. **Service Orchestration (`backend/app/services/`)**
   - `simulation/physics.py`: Shared deterministic compute, contention, affinity, and transfer-time equations used identically by both the simulator and ML dataset generator.
   - `simulation/engine.py`: Runs reproducible discrete-event scheduling simulations and rolls up node utilization, load imbalance, deadline adherence, and energy metrics.
   - `simulation/dask_adapter.py`: Optional local in-process Dask delayed execution adapter for validating task-graph dispatch.
   - `scheduling/strategies.py`: Strategy implementations (`RoundRobinScheduler`, `FCFSScheduler`, `LeastLoadedScheduler`, `MLIntelligentScheduler`).
   - `energy/estimator.py`: Analytical CMOS dynamic power, idle baseline, PUE overhead, and CO₂e estimation.
   - `machine_learning/pipeline.py`: Dataset synthesis, strict train/test split, Scikit-learn `Pipeline`, baseline comparison, `joblib` persistence, and runtime inference wrapper.
   - `reporting/generator.py`: CSV and ReportLab PDF export builders.

4. **Database Abstraction (`backend/app/database/`)**
   - Uses SQLAlchemy 2.x ORM models (`cluster_config`, `compute_nodes`, `workloads`, `experiment_runs`, `simulation_executions`, `ml_model_artifacts`).
   - Defaults to SQLite (`orbit.db`) and supports PostgreSQL by configuring `ORBIT_DATABASE_URL`.

## Data Flow

```text
React Client
  ──(HTTP JSON / CSV FormData)──▶ FastAPI Routes (Pydantic Validation)
                                      │
                                      ├──▶ SQLAlchemy Session (SQLite / PostgreSQL)
                                      ├──▶ Simulation Engine ──▶ Scheduling Strategy
                                      │         │                    └──▶ ML Predictor (.joblib)
                                      │         └──▶ Energy Estimator (Wh / gCO2e)
                                      └──▶ Report Generator (CSV / ReportLab PDF)
```
