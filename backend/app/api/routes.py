"""FastAPI REST API routes for ORBIT."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.database.session import get_db
from app.database.seed import WORKLOAD_TEMPLATES
from app.models.db_models import ComputeNodeModel, ExperimentRunModel, WorkloadModel
from app.schemas.domain import (
    CSVImportResult,
    ClusterConfigOut,
    ClusterConfigUpdate,
    CompareRequest,
    CompareResponse,
    ExperimentDetailOut,
    ExperimentSaveRequest,
    ExperimentSummaryOut,
    MLModelStatusOut,
    MLPredictRequest,
    MLPredictResponse,
    MLPredictionItem,
    MLTrainRequest,
    MissionControlOverview,
    MultiRunPoint,
    MultiRunRequest,
    NodeCreate,
    NodeOut,
    NodeUpdate,
    SchedulingStrategy,
    SimulationRequest,
    SimulationResultOut,
    WorkloadCreate,
    WorkloadOut,
    WorkloadTemplateOut,
    WorkloadType,
)
from app.services.energy.estimator import ENERGY_DISCLAIMER, ENERGY_METHODOLOGY_NAME, NodePowerSpec, estimate_workload_active_energy_wh
from app.services.machine_learning.pipeline import (
    get_active_model_status,
    load_active_predictor,
    train_and_persist_model,
)
from app.services.reporting.generator import generate_experiment_csv, generate_experiment_pdf
from app.services.simulation.dask_adapter import is_dask_available
from app.services.simulation.physics import SimNodeState, SimWorkload, is_node_eligible
from app.services.simulation.service import (
    compare_strategies_for_cluster,
    execute_simulation_for_cluster,
    get_or_create_cluster_config,
    persist_experiment_run,
    reset_cluster_state,
    run_multi_seed_comparison,
)
from app.utils.helpers import round_metric, short_id


router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Health & Mission Control Overview
# ---------------------------------------------------------------------------

@router.get("/health", tags=["System"])
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "dask_available": is_dask_available(),
    }


@router.get("/overview", response_model=MissionControlOverview, tags=["Mission Control"])
def get_mission_control_overview(db: Session = Depends(get_db)) -> MissionControlOverview:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    workloads = db.query(WorkloadModel).all()
    recent_exps = (
        db.query(ExperimentRunModel)
        .order_by(ExperimentRunModel.created_at.desc())
        .limit(8)
        .all()
    )
    ml_status = get_active_model_status(db)

    active_nodes = [n for n in nodes if n.enabled]
    disabled_nodes = len(nodes) - len(active_nodes)
    total_cpu = sum(n.cpu_cores for n in active_nodes)
    used_cpu = sum(n.cpu_cores * (n.current_cpu_utilization / 100.0) for n in active_nodes)
    total_mem = sum(n.memory_gb for n in active_nodes)
    used_mem = sum(n.memory_gb * (n.current_memory_utilization / 100.0) for n in active_nodes)

    pending = sum(1 for w in workloads if w.status == "pending")
    completed = sum(1 for w in workloads if w.status == "completed")
    unassignable = sum(1 for w in workloads if w.status == "unassignable")
    has_demo = any(w.is_demo for w in workloads)

    latest = recent_exps[0] if recent_exps else None
    if len(active_nodes) == 0:
        cluster_status = "degraded"
    elif pending > 0 and completed == 0:
        cluster_status = "standby"
    else:
        cluster_status = "nominal"

    return MissionControlOverview(
        cluster=ClusterConfigOut.model_validate(cfg),
        cluster_status=cluster_status,
        data_source_label="Simulated Cluster + Demonstration Workloads" if has_demo else "Simulated Cluster (User Workloads)",
        total_nodes=len(nodes),
        active_nodes=len(active_nodes),
        disabled_nodes=disabled_nodes,
        total_cpu_cores=total_cpu,
        available_cpu_cores=round_metric(max(0.0, total_cpu - used_cpu), 2),
        total_memory_gb=round_metric(total_mem, 2),
        available_memory_gb=round_metric(max(0.0, total_mem - used_mem), 2),
        pending_workloads=pending,
        completed_workloads=completed,
        unassignable_workloads=unassignable,
        total_workloads=len(workloads),
        avg_execution_time_s=round_metric(latest.avg_execution_time_s, 2) if latest else 0.0,
        total_estimated_energy_wh=round_metric(latest.total_energy_wh, 4) if latest else 0.0,
        latest_makespan_s=round_metric(latest.makespan_s, 2) if latest else 0.0,
        latest_load_imbalance=round_metric(latest.load_imbalance_index, 4) if latest else 0.0,
        ml_model_ready=ml_status.trained,
        ml_r2_score=ml_status.metrics.get("r2") if ml_status.trained else None,
        dask_enabled=settings.enable_dask,
        dask_available=is_dask_available(),
        latest_experiment=ExperimentSummaryOut.model_validate(latest) if latest else None,
        recent_experiments=[ExperimentSummaryOut.model_validate(e) for e in recent_exps],
        nodes=[NodeOut.model_validate(n) for n in nodes],
    )


# ---------------------------------------------------------------------------
# Cluster Configuration & Node Management
# ---------------------------------------------------------------------------

@router.get("/cluster/config", response_model=ClusterConfigOut, tags=["Cluster"])
def get_cluster_config(db: Session = Depends(get_db)) -> ClusterConfigOut:
    return ClusterConfigOut.model_validate(get_or_create_cluster_config(db))


@router.put("/cluster/config", response_model=ClusterConfigOut, tags=["Cluster"])
def update_cluster_config(payload: ClusterConfigUpdate, db: Session = Depends(get_db)) -> ClusterConfigOut:
    cfg = get_or_create_cluster_config(db)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key == "active_strategy" and value is not None:
            setattr(cfg, key, value.value if hasattr(value, "value") else str(value))
        else:
            setattr(cfg, key, value)
    db.commit()
    db.refresh(cfg)
    return ClusterConfigOut.model_validate(cfg)


@router.get("/nodes", response_model=list[NodeOut], tags=["Cluster"])
def list_nodes(db: Session = Depends(get_db)) -> list[NodeOut]:
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    return [NodeOut.model_validate(n) for n in nodes]


@router.post("/nodes", response_model=NodeOut, status_code=201, tags=["Cluster"])
def create_node(payload: NodeCreate, db: Session = Depends(get_db)) -> NodeOut:
    if db.query(ComputeNodeModel).count() >= settings.max_cluster_nodes:
        raise ValidationDomainError(f"Maximum cluster size ({settings.max_cluster_nodes} nodes) reached.")
    if payload.max_power_watts < payload.idle_power_watts:
        raise ValidationDomainError("max_power_watts must be greater than or equal to idle_power_watts.")

    node_id = payload.id or f"ORB-{db.query(ComputeNodeModel).count() + 1:02d}"
    if db.get(ComputeNodeModel, node_id) is not None:
        # Avoid collisions when nodes were previously deleted
        if payload.id is not None:
            raise ConflictError(f"Node ID '{node_id}' already exists.")
        node_id = short_id("ORB").upper()[:10]

    node = ComputeNodeModel(
        id=node_id,
        name=payload.name,
        node_class=payload.node_class.value,
        cpu_cores=payload.cpu_cores,
        cpu_speed_ghz=payload.cpu_speed_ghz,
        memory_gb=payload.memory_gb,
        idle_power_watts=payload.idle_power_watts,
        max_power_watts=payload.max_power_watts,
        network_bandwidth_gbps=payload.network_bandwidth_gbps,
        orbit_ring=payload.orbit_ring,
        orbit_angle_deg=payload.orbit_angle_deg,
        enabled=payload.enabled,
        status="idle" if payload.enabled else "disabled",
    )
    db.add(node)
    db.commit()
    db.refresh(node)
    return NodeOut.model_validate(node)


@router.patch("/nodes/{node_id}", response_model=NodeOut, tags=["Cluster"])
def update_node(node_id: str, payload: NodeUpdate, db: Session = Depends(get_db)) -> NodeOut:
    node = db.get(ComputeNodeModel, node_id)
    if node is None:
        raise NotFoundError("Compute node", node_id)

    data = payload.model_dump(exclude_unset=True)
    new_idle = data.get("idle_power_watts", node.idle_power_watts)
    new_max = data.get("max_power_watts", node.max_power_watts)
    if new_max < new_idle:
        raise ValidationDomainError("max_power_watts must be greater than or equal to idle_power_watts.")

    for key, value in data.items():
        if key == "node_class" and value is not None:
            setattr(node, key, value.value if hasattr(value, "value") else str(value))
        else:
            setattr(node, key, value)

    if "enabled" in data:
        if not node.enabled:
            node.status = "disabled"
            node.current_cpu_utilization = 0.0
            node.current_memory_utilization = 0.0
            node.assigned_workload_count = 0
            # Detach workloads assigned to a disabled node back to pending
            db.query(WorkloadModel).filter(WorkloadModel.assigned_node_id == node.id).update(
                {"assigned_node_id": None, "status": "pending", "estimated_exec_time_s": None, "estimated_energy_wh": None}
            )
        elif node.status == "disabled":
            node.status = "idle"

    db.commit()
    db.refresh(node)
    return NodeOut.model_validate(node)


@router.delete("/nodes/{node_id}", tags=["Cluster"])
def delete_node(node_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    node = db.get(ComputeNodeModel, node_id)
    if node is None:
        raise NotFoundError("Compute node", node_id)
    db.query(WorkloadModel).filter(WorkloadModel.assigned_node_id == node_id).update(
        {"assigned_node_id": None, "status": "pending", "estimated_exec_time_s": None, "estimated_energy_wh": None}
    )
    db.delete(node)
    db.commit()
    return {"deleted": node_id}


# ---------------------------------------------------------------------------
# Workloads & CSV Import
# ---------------------------------------------------------------------------

@router.get("/workloads/templates", response_model=list[WorkloadTemplateOut], tags=["Workloads"])
def get_workload_templates() -> list[WorkloadTemplateOut]:
    return WORKLOAD_TEMPLATES


@router.get("/workloads", response_model=list[WorkloadOut], tags=["Workloads"])
def list_workloads(
    status: str | None = Query(default=None),
    workload_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[WorkloadOut]:
    query = db.query(WorkloadModel).order_by(WorkloadModel.created_at.desc(), WorkloadModel.id)
    if status:
        query = query.filter(WorkloadModel.status == status)
    if workload_type:
        query = query.filter(WorkloadModel.workload_type == workload_type)
    return [WorkloadOut.model_validate(w) for w in query.all()]


@router.post("/workloads", response_model=WorkloadOut, status_code=201, tags=["Workloads"])
def create_workload(payload: WorkloadCreate, db: Session = Depends(get_db)) -> WorkloadOut:
    wl = WorkloadModel(
        id=short_id("WK").upper()[:10],
        name=payload.name,
        workload_type=payload.workload_type.value,
        cpu_demand_cores=payload.cpu_demand_cores,
        compute_units=payload.compute_units,
        memory_gb=payload.memory_gb,
        input_size_mb=payload.input_size_mb,
        priority=payload.priority,
        deadline_seconds=payload.deadline_seconds,
        status="pending",
        is_demo=False,
    )
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return WorkloadOut.model_validate(wl)


@router.delete("/workloads/{workload_id}", tags=["Workloads"])
def delete_workload(workload_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    wl = db.get(WorkloadModel, workload_id)
    if wl is None:
        raise NotFoundError("Workload", workload_id)
    db.delete(wl)
    db.commit()
    return {"deleted": workload_id}


@router.post("/workloads/import-csv", response_model=CSVImportResult, tags=["Workloads"])
async def import_workloads_csv(file: UploadFile = File(...), db: Session = Depends(get_db)) -> CSVImportResult:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise ValidationDomainError("Only .csv files are accepted for workload import.")

    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise ValidationDomainError("CSV file exceeds 2 MB size limit.")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationDomainError("CSV must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    required_cols = {"name", "workload_type", "cpu_demand_cores", "compute_units", "memory_gb", "input_size_mb"}
    if not reader.fieldnames or not required_cols.issubset({c.strip() for c in reader.fieldnames}):
        missing = sorted(required_cols - {c.strip() for c in (reader.fieldnames or [])})
        raise ValidationDomainError(f"CSV is missing required columns: {', '.join(missing)}")

    imported: list[WorkloadModel] = []
    errors: list[dict[str, Any]] = []
    valid_types = {t.value for t in WorkloadType}

    for row_num, row in enumerate(reader, start=2):
        if len(imported) + len(errors) >= settings.max_workloads_per_batch:
            errors.append({"row": row_num, "error": f"Batch limit ({settings.max_workloads_per_batch}) exceeded."})
            break
        try:
            cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
            w_type = cleaned["workload_type"]
            if w_type not in valid_types:
                raise ValueError(f"Invalid workload_type '{w_type}'. Allowed: {sorted(valid_types)}")

            validated = WorkloadCreate(
                name=cleaned["name"],
                workload_type=WorkloadType(w_type),
                cpu_demand_cores=float(cleaned["cpu_demand_cores"]),
                compute_units=float(cleaned["compute_units"]),
                memory_gb=float(cleaned["memory_gb"]),
                input_size_mb=float(cleaned["input_size_mb"]),
                priority=int(cleaned.get("priority") or 3),
                deadline_seconds=float(cleaned.get("deadline_seconds") or 120.0),
            )
            wl = WorkloadModel(
                id=short_id("WK").upper()[:10],
                name=validated.name,
                workload_type=validated.workload_type.value,
                cpu_demand_cores=validated.cpu_demand_cores,
                compute_units=validated.compute_units,
                memory_gb=validated.memory_gb,
                input_size_mb=validated.input_size_mb,
                priority=validated.priority,
                deadline_seconds=validated.deadline_seconds,
                status="pending",
                is_demo=False,
            )
            db.add(wl)
            imported.append(wl)
        except Exception as exc:
            errors.append({"row": row_num, "error": str(exc)})

    if imported:
        db.commit()
        for item in imported:
            db.refresh(item)

    return CSVImportResult(
        imported_count=len(imported),
        rejected_count=len(errors),
        imported_workloads=[WorkloadOut.model_validate(w) for w in imported],
        errors=errors,
    )


# ---------------------------------------------------------------------------
# Simulation & Scheduling Comparison
# ---------------------------------------------------------------------------

@router.post("/simulations/run", response_model=SimulationResultOut, tags=["Simulation"])
def run_cluster_simulation(payload: SimulationRequest, db: Session = Depends(get_db)) -> SimulationResultOut:
    return execute_simulation_for_cluster(db, payload)


@router.post("/simulations/compare", response_model=CompareResponse, tags=["Simulation"])
def compare_scheduling_strategies(payload: CompareRequest, db: Session = Depends(get_db)) -> CompareResponse:
    return compare_strategies_for_cluster(db, payload)


@router.post("/simulations/multi-run", response_model=list[MultiRunPoint], tags=["Simulation"])
def run_multi_run_benchmark(payload: MultiRunRequest, db: Session = Depends(get_db)) -> list[MultiRunPoint]:
    return run_multi_seed_comparison(db, payload)


@router.post("/simulations/reset", tags=["Simulation"])
def reset_simulation(restore_defaults: bool = Query(default=False), db: Session = Depends(get_db)) -> dict[str, Any]:
    reset_cluster_state(db, restore_defaults=restore_defaults)
    return {"status": "reset", "restored_defaults": restore_defaults}


# ---------------------------------------------------------------------------
# Machine Learning Engine
# ---------------------------------------------------------------------------

@router.get("/ml/status", response_model=MLModelStatusOut, tags=["Machine Learning"])
def get_ml_status(db: Session = Depends(get_db)) -> MLModelStatusOut:
    return get_active_model_status(db)


@router.post("/ml/train", response_model=MLModelStatusOut, tags=["Machine Learning"])
def train_ml_model(payload: MLTrainRequest, db: Session = Depends(get_db)) -> MLModelStatusOut:
    return train_and_persist_model(db, payload)


@router.post("/ml/predict", response_model=MLPredictResponse, tags=["Machine Learning"])
def predict_best_node(payload: MLPredictRequest, db: Session = Depends(get_db)) -> MLPredictResponse:
    predictor = load_active_predictor(db, required=True)
    assert predictor is not None

    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    if not nodes:
        raise ValidationDomainError("No compute nodes configured in the cluster.")

    if payload.workload_id:
        wl_row = db.get(WorkloadModel, payload.workload_id)
        if wl_row is None:
            raise NotFoundError("Workload", payload.workload_id)
        workload = SimWorkload(
            id=wl_row.id,
            name=wl_row.name,
            workload_type=wl_row.workload_type,
            cpu_demand_cores=wl_row.cpu_demand_cores,
            compute_units=wl_row.compute_units,
            memory_gb=wl_row.memory_gb,
            input_size_mb=wl_row.input_size_mb,
            priority=wl_row.priority,
            deadline_seconds=wl_row.deadline_seconds,
        )
    else:
        workload = SimWorkload(
            id="PREVIEW",
            name="Prediction Query",
            workload_type=payload.workload_type.value,
            cpu_demand_cores=payload.cpu_demand_cores,
            compute_units=payload.compute_units,
            memory_gb=payload.memory_gb,
            input_size_mb=payload.input_size_mb,
            priority=payload.priority,
            deadline_seconds=payload.deadline_seconds,
        )

    predictions: list[MLPredictionItem] = []
    best_node_id: str | None = None
    best_score = float("inf")

    for n in nodes:
        sim_node = SimNodeState(
            id=n.id,
            name=n.name,
            node_class=n.node_class,
            cpu_cores=n.cpu_cores,
            cpu_speed_ghz=n.cpu_speed_ghz,
            memory_gb=n.memory_gb,
            idle_power_watts=n.idle_power_watts,
            max_power_watts=n.max_power_watts,
            network_bandwidth_gbps=n.network_bandwidth_gbps,
            enabled=n.enabled,
        )
        eligible, reason = is_node_eligible(sim_node, workload)
        if not eligible:
            predictions.append(
                MLPredictionItem(
                    node_id=n.id,
                    node_name=n.name,
                    eligible=False,
                    ineligible_reason=reason,
                    predicted_exec_time_s=None,
                    predicted_energy_wh=None,
                    score=None,
                    recommended=False,
                )
            )
            continue

        hist_s = 18.0
        pred_s = predictor.predict_execution_time(
            workload=workload,
            node=sim_node,
            current_node_utilization_pct=n.current_cpu_utilization,
            queued_tasks=n.assigned_workload_count,
            historical_avg_exec_s=hist_s,
        )
        _, est_wh = estimate_workload_active_energy_wh(
            NodePowerSpec(n.cpu_cores, n.idle_power_watts, n.max_power_watts),
            workload.cpu_demand_cores,
            pred_s,
        )
        score = pred_s + est_wh * 3.6 + (n.assigned_workload_count * 2.5)
        if score < best_score:
            best_score = score
            best_node_id = n.id
        predictions.append(
            MLPredictionItem(
                node_id=n.id,
                node_name=n.name,
                eligible=True,
                predicted_exec_time_s=round_metric(pred_s, 3),
                predicted_energy_wh=round_metric(est_wh, 4),
                score=round_metric(score, 3),
                recommended=False,
            )
        )

    for item in predictions:
        if item.node_id == best_node_id:
            item.recommended = True

    predictions.sort(key=lambda item: (not item.eligible, item.score if item.score is not None else float("inf")))
    return MLPredictResponse(
        model_id=predictor.model_id,
        algorithm=predictor.algorithm,
        recommended_node_id=best_node_id,
        predictions=predictions,
    )


# ---------------------------------------------------------------------------
# Energy Intelligence
# ---------------------------------------------------------------------------

@router.get("/energy/summary", tags=["Energy"])
def get_energy_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    latest = (
        db.query(ExperimentRunModel)
        .order_by(ExperimentRunModel.created_at.desc())
        .first()
    )
    enabled_nodes = [n for n in nodes if n.enabled]
    total_idle_w = sum(n.idle_power_watts for n in enabled_nodes)
    total_max_w = sum(n.max_power_watts for n in enabled_nodes)

    return {
        "methodology": ENERGY_METHODOLOGY_NAME,
        "disclaimer": ENERGY_DISCLAIMER,
        "is_simulated_estimate": True,
        "cluster_parameters": {
            "pue_factor": cfg.pue_factor,
            "grid_carbon_g_per_kwh": cfg.grid_carbon_g_per_kwh,
            "enabled_nodes": len(enabled_nodes),
            "combined_idle_power_watts": round_metric(total_idle_w, 1),
            "combined_max_power_watts": round_metric(total_max_w, 1),
        },
        "equations": [
            "P_active(w, n) = (P_max(n) - P_idle(n)) × min(1, cpu_demand / node_cores)^1.1",
            "E_active(w, n) = P_active(w, n) × exec_time_s / 3600  [Wh]",
            "E_idle(n) = P_idle(n) × makespan_s / 3600  [Wh]",
            "E_total = PUE × Σ_n (E_idle(n) + Σ_w E_active(w, n))  [Wh]",
            "CO2e (g) = (E_total / 1000) × grid_carbon_g_per_kwh",
        ],
        "node_power_profiles": [
            {
                "node_id": n.id,
                "node_name": n.name,
                "node_class": n.node_class,
                "enabled": n.enabled,
                "idle_power_watts": n.idle_power_watts,
                "max_power_watts": n.max_power_watts,
                "dynamic_span_watts": round_metric(n.max_power_watts - n.idle_power_watts, 1),
                "watts_per_core": round_metric(n.max_power_watts / max(n.cpu_cores, 1), 2),
            }
            for n in nodes
        ],
        "latest_experiment_energy": latest.metrics_snapshot.get("energy") if latest else None,
        "latest_experiment_nodes": latest.metrics_snapshot.get("node_metrics") if latest else [],
    }


# ---------------------------------------------------------------------------
# Experiments & Reports (CSV / PDF)
# ---------------------------------------------------------------------------

@router.get("/experiments", response_model=list[ExperimentSummaryOut], tags=["Experiments"])
def list_experiments(limit: int = Query(default=30, ge=1, le=200), db: Session = Depends(get_db)) -> list[ExperimentSummaryOut]:
    rows = db.query(ExperimentRunModel).order_by(ExperimentRunModel.created_at.desc()).limit(limit).all()
    return [ExperimentSummaryOut.model_validate(r) for r in rows]


@router.post("/experiments", response_model=ExperimentDetailOut, status_code=201, tags=["Experiments"])
def save_experiment(payload: ExperimentSaveRequest, db: Session = Depends(get_db)) -> ExperimentDetailOut:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    sim_res = execute_simulation_for_cluster(
        db,
        SimulationRequest(
            strategy=payload.strategy,
            seed=payload.seed,
            persist_experiment=False,
            update_live_state=True,
            experiment_name=payload.name,
            description=payload.description,
        ),
    )

    comp_rows = None
    if payload.include_comparison:
        comp = compare_strategies_for_cluster(
            db,
            CompareRequest(
                seed=sim_res.seed,
                persist_experiment=False,
            ),
        )
        comp_rows = [r.model_dump() for r in comp.rows]

    exp = persist_experiment_run(
        db=db,
        result=sim_res,
        cluster_cfg=cfg,
        nodes=nodes,
        description=payload.description,
        comparison_rows=comp_rows,
    )
    return _experiment_to_detail(exp)


@router.get("/experiments/{experiment_id}", response_model=ExperimentDetailOut, tags=["Experiments"])
def get_experiment(experiment_id: str, db: Session = Depends(get_db)) -> ExperimentDetailOut:
    exp = db.get(ExperimentRunModel, experiment_id)
    if exp is None:
        raise NotFoundError("Experiment", experiment_id)
    return _experiment_to_detail(exp)


@router.delete("/experiments/{experiment_id}", tags=["Experiments"])
def delete_experiment(experiment_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    exp = db.get(ExperimentRunModel, experiment_id)
    if exp is None:
        raise NotFoundError("Experiment", experiment_id)
    db.delete(exp)
    db.commit()
    return {"deleted": experiment_id}


@router.get("/experiments/{experiment_id}/report/csv", tags=["Reports"])
def download_experiment_csv(experiment_id: str, db: Session = Depends(get_db)) -> Response:
    exp = db.get(ExperimentRunModel, experiment_id)
    if exp is None:
        raise NotFoundError("Experiment", experiment_id)
    csv_text = generate_experiment_csv(exp)
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="orbit-{exp.id}.csv"'},
    )


@router.get("/experiments/{experiment_id}/report/pdf", tags=["Reports"])
def download_experiment_pdf(experiment_id: str, db: Session = Depends(get_db)) -> Response:
    exp = db.get(ExperimentRunModel, experiment_id)
    if exp is None:
        raise NotFoundError("Experiment", experiment_id)
    pdf_bytes = generate_experiment_pdf(exp)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="orbit-{exp.id}.pdf"'},
    )


def _experiment_to_detail(exp: ExperimentRunModel) -> ExperimentDetailOut:
    return ExperimentDetailOut(
        **ExperimentSummaryOut.model_validate(exp).model_dump(),
        config_snapshot=exp.config_snapshot,
        metrics_snapshot=exp.metrics_snapshot,
        comparison_snapshot=exp.comparison_snapshot,
        assignments=[
            {
                "workload_id": a.workload_id,
                "workload_name": a.workload_name,
                "workload_type": a.workload_type,
                "node_id": a.node_id,
                "status": a.status,
                "start_time_s": a.start_time_s,
                "execution_time_s": a.execution_time_s,
                "transfer_time_s": a.transfer_time_s,
                "end_time_s": a.end_time_s,
                "estimated_energy_wh": a.estimated_energy_wh,
                "deadline_met": a.deadline_met,
                "reason": a.reason,
            }
            for a in exp.assignments
        ],
    )
