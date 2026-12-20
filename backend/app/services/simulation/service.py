"""Service orchestration layer connecting DB models, simulator, ML, and reporting."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.exceptions import ModelNotReadyError, ValidationDomainError
from app.models.db_models import (
    ClusterConfigModel,
    ComputeNodeModel,
    ExperimentRunModel,
    SimulationExecutionModel,
    WorkloadModel,
)
from app.schemas.domain import (
    CompareRequest,
    CompareResponse,
    MultiRunPoint,
    MultiRunRequest,
    SchedulingStrategy,
    SimulationRequest,
    SimulationResultOut,
    StrategyComparisonRow,
)
from app.services.machine_learning.pipeline import load_active_predictor
from app.services.scheduling.strategies import STRATEGY_LABELS
from app.services.simulation.engine import run_simulation
from app.services.simulation.physics import SimNodeState, SimWorkload
from app.utils.helpers import short_id


def get_or_create_cluster_config(db: Session) -> ClusterConfigModel:
    cfg = db.get(ClusterConfigModel, 1)
    if cfg is None:
        cfg = ClusterConfigModel(id=1)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return cfg


def _to_sim_nodes(nodes: list[ComputeNodeModel]) -> list[SimNodeState]:
    return [
        SimNodeState(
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
        for n in nodes
    ]


def _to_sim_workloads(workloads: list[WorkloadModel]) -> list[SimWorkload]:
    return [
        SimWorkload(
            id=w.id,
            name=w.name,
            workload_type=w.workload_type,
            cpu_demand_cores=w.cpu_demand_cores,
            compute_units=w.compute_units,
            memory_gb=w.memory_gb,
            input_size_mb=w.input_size_mb,
            priority=w.priority,
            deadline_seconds=w.deadline_seconds,
        )
        for w in workloads
    ]


def _snapshot_nodes(nodes: list[ComputeNodeModel]) -> list[dict]:
    return [
        {
            "id": n.id,
            "name": n.name,
            "node_class": n.node_class,
            "cpu_cores": n.cpu_cores,
            "cpu_speed_ghz": n.cpu_speed_ghz,
            "memory_gb": n.memory_gb,
            "idle_power_watts": n.idle_power_watts,
            "max_power_watts": n.max_power_watts,
            "network_bandwidth_gbps": n.network_bandwidth_gbps,
            "enabled": n.enabled,
        }
        for n in nodes
    ]


def persist_experiment_run(
    db: Session,
    result: SimulationResultOut,
    cluster_cfg: ClusterConfigModel,
    nodes: list[ComputeNodeModel],
    description: str = "",
    comparison_rows: list[dict] | None = None,
) -> ExperimentRunModel:
    exp_id = short_id("exp")
    exp = ExperimentRunModel(
        id=exp_id,
        name=result.name,
        description=description,
        strategy=result.strategy.value,
        execution_mode=result.execution_mode,
        seed=result.seed,
        node_count=result.node_count,
        workload_count=result.workload_count,
        completed_count=result.completed_count,
        failed_count=result.unassignable_count,
        total_execution_time_s=result.total_execution_time_s,
        makespan_s=result.makespan_s,
        avg_execution_time_s=result.avg_execution_time_s,
        avg_cpu_utilization=result.avg_cpu_utilization_pct,
        avg_memory_utilization=result.avg_memory_utilization_pct,
        load_imbalance_index=result.load_imbalance_index,
        total_energy_wh=result.energy.total_energy_wh,
        energy_per_workload_wh=result.energy.energy_per_workload_wh,
        estimated_co2_g=result.energy.estimated_co2_g,
        deadline_met_rate=result.deadline_met_rate,
        config_snapshot={
            "cluster_name": cluster_cfg.name,
            "network_latency_ms": cluster_cfg.network_latency_ms,
            "pue_factor": cluster_cfg.pue_factor,
            "grid_carbon_g_per_kwh": cluster_cfg.grid_carbon_g_per_kwh,
            "nodes": _snapshot_nodes(nodes),
        },
        metrics_snapshot={
            "energy": result.energy.model_dump(),
            "node_metrics": [m.model_dump() for m in result.node_metrics],
            "assumptions": result.assumptions,
            "dask_status": result.dask_status,
        },
        comparison_snapshot=comparison_rows,
    )
    db.add(exp)
    db.flush()

    for a in result.assignments:
        db.add(
            SimulationExecutionModel(
                experiment_id=exp_id,
                workload_id=a.workload_id,
                workload_name=a.workload_name,
                workload_type=a.workload_type,
                node_id=a.node_id,
                status=a.status,
                start_time_s=a.start_time_s,
                execution_time_s=a.execution_time_s,
                end_time_s=a.end_time_s,
                transfer_time_s=a.transfer_time_s,
                estimated_energy_wh=a.estimated_energy_wh,
                deadline_met=a.deadline_met,
                reason=a.reason,
            )
        )

    db.commit()
    db.refresh(exp)
    return exp


def execute_simulation_for_cluster(db: Session, request: SimulationRequest) -> SimulationResultOut:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    if not nodes:
        raise ValidationDomainError("Cannot run simulation: no compute nodes configured in the cluster.")

    query = db.query(WorkloadModel).order_by(WorkloadModel.created_at, WorkloadModel.id)
    if request.workload_ids:
        query = query.filter(WorkloadModel.id.in_(request.workload_ids))
    workloads = query.all()
    if not workloads:
        raise ValidationDomainError("Cannot run simulation: no workloads available.")

    seed = request.seed if request.seed is not None else cfg.default_seed
    ml_predictor = None
    if request.strategy == SchedulingStrategy.ML_INTELLIGENT:
        ml_predictor = load_active_predictor(db, required=True)

    result = run_simulation(
        nodes=_to_sim_nodes(nodes),
        workloads=_to_sim_workloads(workloads),
        strategy=request.strategy,
        seed=seed,
        network_latency_ms=cfg.network_latency_ms,
        pue_factor=cfg.pue_factor,
        grid_carbon_g_per_kwh=cfg.grid_carbon_g_per_kwh,
        ml_predictor=ml_predictor,
        experiment_name=request.experiment_name,
        use_dask=request.use_dask,
    )

    if request.update_live_state:
        cfg.active_strategy = request.strategy.value
        node_map = {n.id: n for n in nodes}
        for nm in result.node_metrics:
            db_node = node_map.get(nm.node_id)
            if db_node is None:
                continue
            db_node.current_cpu_utilization = nm.cpu_utilization_pct
            db_node.current_memory_utilization = nm.memory_utilization_pct
            db_node.assigned_workload_count = nm.assigned_workloads
            if not db_node.enabled:
                db_node.status = "disabled"
            elif nm.assigned_workloads > 0:
                db_node.status = "active"
            else:
                db_node.status = "idle"

        wl_map = {w.id: w for w in workloads}
        for assign in result.assignments:
            db_wl = wl_map.get(assign.workload_id)
            if db_wl is None:
                continue
            db_wl.status = assign.status
            db_wl.assigned_node_id = assign.node_id
            db_wl.estimated_exec_time_s = assign.execution_time_s if assign.status == "completed" else None
            db_wl.estimated_energy_wh = assign.estimated_energy_wh if assign.status == "completed" else None
        db.commit()

    if request.persist_experiment:
        exp = persist_experiment_run(db, result, cfg, nodes, description=request.description)
        result.experiment_id = exp.id

    return result


def compare_strategies_for_cluster(db: Session, request: CompareRequest) -> CompareResponse:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    if not nodes:
        raise ValidationDomainError("Cannot compare strategies: no compute nodes configured.")

    query = db.query(WorkloadModel).order_by(WorkloadModel.created_at, WorkloadModel.id)
    if request.workload_ids:
        query = query.filter(WorkloadModel.id.in_(request.workload_ids))
    workloads = query.all()
    if not workloads:
        raise ValidationDomainError("Cannot compare strategies: no workloads available.")

    seed = request.seed if request.seed is not None else cfg.default_seed
    ml_predictor = load_active_predictor(db, required=False)

    sim_nodes = _to_sim_nodes(nodes)
    sim_workloads = _to_sim_workloads(workloads)
    enabled_count = sum(1 for n in sim_nodes if n.enabled)

    rows: list[StrategyComparisonRow] = []
    details: dict[str, SimulationResultOut] = {}

    for strategy in request.strategies:
        if strategy == SchedulingStrategy.ML_INTELLIGENT and ml_predictor is None:
            rows.append(
                StrategyComparisonRow(
                    strategy=strategy,
                    strategy_label=STRATEGY_LABELS[strategy],
                    completed_count=0,
                    unassignable_count=len(sim_workloads),
                    total_execution_time_s=0.0,
                    makespan_s=0.0,
                    avg_execution_time_s=0.0,
                    avg_cpu_utilization_pct=0.0,
                    avg_memory_utilization_pct=0.0,
                    load_imbalance_index=0.0,
                    total_energy_wh=0.0,
                    energy_per_workload_wh=0.0,
                    estimated_co2_g=0.0,
                    deadline_met_rate=0.0,
                    available=False,
                    note="Train the ML model first to include ML Intelligent Scheduling.",
                )
            )
            continue

        res = run_simulation(
            nodes=sim_nodes,
            workloads=sim_workloads,
            strategy=strategy,
            seed=seed,
            network_latency_ms=cfg.network_latency_ms,
            pue_factor=cfg.pue_factor,
            grid_carbon_g_per_kwh=cfg.grid_carbon_g_per_kwh,
            ml_predictor=ml_predictor,
            experiment_name=f"{STRATEGY_LABELS[strategy]} Comparison (seed {seed})",
        )
        details[strategy.value] = res
        rows.append(
            StrategyComparisonRow(
                strategy=strategy,
                strategy_label=res.strategy_label,
                completed_count=res.completed_count,
                unassignable_count=res.unassignable_count,
                total_execution_time_s=res.total_execution_time_s,
                makespan_s=res.makespan_s,
                avg_execution_time_s=res.avg_execution_time_s,
                avg_cpu_utilization_pct=res.avg_cpu_utilization_pct,
                avg_memory_utilization_pct=res.avg_memory_utilization_pct,
                load_imbalance_index=res.load_imbalance_index,
                total_energy_wh=res.energy.total_energy_wh,
                energy_per_workload_wh=res.energy.energy_per_workload_wh,
                estimated_co2_g=res.energy.estimated_co2_g,
                deadline_met_rate=res.deadline_met_rate,
                available=True,
            )
        )

    available_rows = [r for r in rows if r.available and r.completed_count > 0]
    best_makespan = min(available_rows, key=lambda r: r.makespan_s).strategy if available_rows else None
    best_energy = min(available_rows, key=lambda r: r.total_energy_wh).strategy if available_rows else None
    best_balance = min(available_rows, key=lambda r: r.load_imbalance_index).strategy if available_rows else None

    if request.persist_experiment and best_energy and best_energy.value in details:
        chosen_res = details[best_energy.value]
        chosen_res.name = request.experiment_name or f"Strategy Benchmark (seed {seed})"
        persist_experiment_run(
            db,
            chosen_res,
            cfg,
            nodes,
            description="4-strategy benchmark comparison snapshot.",
            comparison_rows=[r.model_dump() for r in rows],
        )

    return CompareResponse(
        seed=seed,
        workload_count=len(sim_workloads),
        enabled_node_count=enabled_count,
        baseline_strategy=SchedulingStrategy.ROUND_ROBIN,
        best_makespan_strategy=best_makespan,
        best_energy_strategy=best_energy,
        best_balance_strategy=best_balance,
        rows=rows,
        details=details,
    )


def run_multi_seed_comparison(db: Session, request: MultiRunRequest) -> list[MultiRunPoint]:
    cfg = get_or_create_cluster_config(db)
    nodes = db.query(ComputeNodeModel).order_by(ComputeNodeModel.id).all()
    workloads = db.query(WorkloadModel).order_by(WorkloadModel.created_at, WorkloadModel.id).all()
    if not nodes or not workloads:
        raise ValidationDomainError("Cluster nodes and workloads are required for multi-run analysis.")

    ml_predictor = load_active_predictor(db, required=False)
    sim_nodes = _to_sim_nodes(nodes)
    sim_workloads = _to_sim_workloads(workloads)
    points: list[MultiRunPoint] = []

    for run_idx in range(request.runs):
        run_seed = request.base_seed + run_idx * 17
        for strategy in request.strategies:
            if strategy == SchedulingStrategy.ML_INTELLIGENT and ml_predictor is None:
                continue
            res = run_simulation(
                nodes=sim_nodes,
                workloads=sim_workloads,
                strategy=strategy,
                seed=run_seed,
                network_latency_ms=cfg.network_latency_ms,
                pue_factor=cfg.pue_factor,
                grid_carbon_g_per_kwh=cfg.grid_carbon_g_per_kwh,
                ml_predictor=ml_predictor,
            )
            points.append(
                MultiRunPoint(
                    run_index=run_idx + 1,
                    seed=run_seed,
                    strategy=strategy,
                    strategy_label=res.strategy_label,
                    makespan_s=res.makespan_s,
                    total_energy_wh=res.energy.total_energy_wh,
                    load_imbalance_index=res.load_imbalance_index,
                    avg_cpu_utilization_pct=res.avg_cpu_utilization_pct,
                )
            )
    return points


def reset_cluster_state(db: Session, restore_defaults: bool = False) -> None:
    """Reset runtime node metrics and workload assignments (optionally restoring demo seed)."""
    if restore_defaults:
        from app.database.seed import seed_initial_data
        db.query(SimulationExecutionModel).delete()
        db.query(ExperimentRunModel).delete()
        seed_initial_data(db, force_reset=True)
        return

    for node in db.query(ComputeNodeModel).all():
        node.current_cpu_utilization = 0.0
        node.current_memory_utilization = 0.0
        node.assigned_workload_count = 0
        node.status = "idle" if node.enabled else "disabled"

    for wl in db.query(WorkloadModel).all():
        wl.status = "pending"
        wl.assigned_node_id = None
        wl.estimated_exec_time_s = None
        wl.estimated_energy_wh = None

    db.commit()
