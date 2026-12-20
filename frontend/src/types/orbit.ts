export type SchedulingStrategy =
  | 'round_robin'
  | 'fcfs'
  | 'least_loaded'
  | 'ml_intelligent';

export type WorkloadType =
  | 'matrix_multiplication'
  | 'data_preprocessing'
  | 'model_training'
  | 'batch_inference'
  | 'scientific_analysis';

export type NodeClass =
  | 'compute_optimized'
  | 'memory_optimized'
  | 'balanced'
  | 'eco_efficiency';

export interface ClusterConfig {
  id: number;
  name: string;
  description: string;
  active_strategy: SchedulingStrategy;
  default_seed: number;
  network_latency_ms: number;
  pue_factor: number;
  grid_carbon_g_per_kwh: number;
  updated_at: string;
}

export interface ComputeNode {
  id: string;
  name: string;
  node_class: NodeClass;
  cpu_cores: number;
  cpu_speed_ghz: number;
  memory_gb: number;
  idle_power_watts: number;
  max_power_watts: number;
  network_bandwidth_gbps: number;
  orbit_ring: number;
  orbit_angle_deg: number;
  enabled: boolean;
  status: string;
  current_cpu_utilization: number;
  current_memory_utilization: number;
  assigned_workload_count: number;
  created_at: string;
  updated_at: string;
}

export interface NodeCreatePayload {
  id?: string;
  name: string;
  node_class: NodeClass;
  cpu_cores: number;
  cpu_speed_ghz: number;
  memory_gb: number;
  idle_power_watts: number;
  max_power_watts: number;
  network_bandwidth_gbps: number;
  orbit_ring: number;
  orbit_angle_deg: number;
  enabled?: boolean;
}

export interface Workload {
  id: string;
  name: string;
  workload_type: WorkloadType;
  cpu_demand_cores: number;
  compute_units: number;
  memory_gb: number;
  input_size_mb: number;
  priority: number;
  deadline_seconds: number;
  status: string;
  assigned_node_id: string | null;
  estimated_exec_time_s: number | null;
  estimated_energy_wh: number | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface WorkloadCreatePayload {
  name: string;
  workload_type: WorkloadType;
  cpu_demand_cores: number;
  compute_units: number;
  memory_gb: number;
  input_size_mb: number;
  priority: number;
  deadline_seconds: number;
}

export interface WorkloadTemplate {
  key: string;
  name: string;
  workload_type: WorkloadType;
  description: string;
  cpu_demand_cores: number;
  compute_units: number;
  memory_gb: number;
  input_size_mb: number;
  priority: number;
  deadline_seconds: number;
}

export interface CSVImportResult {
  imported_count: number;
  rejected_count: number;
  imported_workloads: Workload[];
  errors: { row: number; error: string }[];
}

export interface Assignment {
  workload_id: string;
  workload_name: string;
  workload_type: string;
  priority: number;
  cpu_demand_cores: number;
  memory_gb: number;
  node_id: string | null;
  node_name: string | null;
  status: string;
  start_time_s: number;
  execution_time_s: number;
  transfer_time_s: number;
  end_time_s: number;
  estimated_energy_wh: number;
  deadline_met: boolean;
  reason: string;
}

export interface NodeSimulationMetrics {
  node_id: string;
  node_name: string;
  node_class: string;
  enabled: boolean;
  cpu_cores: number;
  memory_gb: number;
  assigned_workloads: number;
  busy_time_s: number;
  idle_time_s: number;
  cpu_utilization_pct: number;
  memory_utilization_pct: number;
  peak_memory_gb: number;
  active_energy_wh: number;
  idle_energy_wh: number;
  total_energy_wh: number;
  avg_power_watts: number;
}

export interface EnergySummary {
  methodology: string;
  is_simulated_estimate: boolean;
  disclaimer: string;
  active_energy_wh: number;
  idle_energy_wh: number;
  it_energy_wh: number;
  pue_overhead_wh: number;
  total_energy_wh: number;
  energy_per_workload_wh: number;
  estimated_co2_g: number;
  pue_factor: number;
  grid_carbon_g_per_kwh: number;
  assumptions: string[];
}

export interface SimulationResult {
  experiment_id: string | null;
  name: string;
  strategy: SchedulingStrategy;
  strategy_label: string;
  execution_mode: string;
  is_simulated: boolean;
  seed: number;
  timestamp: string;
  node_count: number;
  enabled_node_count: number;
  workload_count: number;
  completed_count: number;
  unassignable_count: number;
  total_execution_time_s: number;
  makespan_s: number;
  avg_execution_time_s: number;
  avg_cpu_utilization_pct: number;
  avg_memory_utilization_pct: number;
  load_imbalance_index: number;
  deadline_met_rate: number;
  energy: EnergySummary;
  node_metrics: NodeSimulationMetrics[];
  assignments: Assignment[];
  assumptions: string[];
  dask_status: Record<string, unknown> | null;
}

export interface StrategyComparisonRow {
  strategy: SchedulingStrategy;
  strategy_label: string;
  completed_count: number;
  unassignable_count: number;
  total_execution_time_s: number;
  makespan_s: number;
  avg_execution_time_s: number;
  avg_cpu_utilization_pct: number;
  avg_memory_utilization_pct: number;
  load_imbalance_index: number;
  total_energy_wh: number;
  energy_per_workload_wh: number;
  estimated_co2_g: number;
  deadline_met_rate: number;
  available: boolean;
  note: string;
}

export interface CompareResponse {
  seed: number;
  workload_count: number;
  enabled_node_count: number;
  is_simulated: boolean;
  baseline_strategy: SchedulingStrategy;
  best_makespan_strategy: SchedulingStrategy | null;
  best_energy_strategy: SchedulingStrategy | null;
  best_balance_strategy: SchedulingStrategy | null;
  rows: StrategyComparisonRow[];
  details: Record<string, SimulationResult>;
}

export interface MultiRunPoint {
  run_index: number;
  seed: number;
  strategy: SchedulingStrategy;
  strategy_label: string;
  makespan_s: number;
  total_energy_wh: number;
  load_imbalance_index: number;
  avg_cpu_utilization_pct: number;
}

export interface FeatureImportanceItem {
  feature: string;
  label: string;
  importance: number;
}

export interface MLModelStatus {
  trained: boolean;
  model_id: string | null;
  model_name: string | null;
  algorithm: string | null;
  target: string;
  dataset_rows: number;
  train_rows: number;
  test_rows: number;
  random_seed: number;
  metrics: Record<string, number>;
  baseline_metrics: Record<string, number>;
  improvement_vs_baseline: Record<string, number>;
  feature_importance: FeatureImportanceItem[];
  feature_columns: string[];
  dataset_path: string | null;
  trained_at: string | null;
  note: string;
}

export interface MLPredictionItem {
  node_id: string;
  node_name: string;
  eligible: boolean;
  ineligible_reason: string;
  predicted_exec_time_s: number | null;
  predicted_energy_wh: number | null;
  score: number | null;
  recommended: boolean;
}

export interface MLPredictResponse {
  model_id: string;
  algorithm: string;
  recommended_node_id: string | null;
  is_simulated_estimate: boolean;
  predictions: MLPredictionItem[];
}

export interface ExperimentSummary {
  id: string;
  name: string;
  description: string;
  strategy: string;
  execution_mode: string;
  seed: number;
  node_count: number;
  workload_count: number;
  completed_count: number;
  failed_count: number;
  total_execution_time_s: number;
  makespan_s: number;
  avg_execution_time_s: number;
  avg_cpu_utilization: number;
  avg_memory_utilization: number;
  load_imbalance_index: number;
  total_energy_wh: number;
  energy_per_workload_wh: number;
  estimated_co2_g: number;
  deadline_met_rate: number;
  created_at: string;
}

export interface ExperimentDetail extends ExperimentSummary {
  config_snapshot: Record<string, unknown>;
  metrics_snapshot: Record<string, unknown>;
  comparison_snapshot: StrategyComparisonRow[] | null;
  assignments: Assignment[];
}

export interface MissionControlOverview {
  cluster: ClusterConfig;
  cluster_status: 'nominal' | 'standby' | 'degraded';
  data_source_label: string;
  total_nodes: number;
  active_nodes: number;
  disabled_nodes: number;
  total_cpu_cores: number;
  available_cpu_cores: number;
  total_memory_gb: number;
  available_memory_gb: number;
  pending_workloads: number;
  completed_workloads: number;
  unassignable_workloads: number;
  total_workloads: number;
  avg_execution_time_s: number;
  total_estimated_energy_wh: number;
  latest_makespan_s: number;
  latest_load_imbalance: number;
  ml_model_ready: boolean;
  ml_r2_score: number | null;
  dask_enabled: boolean;
  dask_available: boolean;
  latest_experiment: ExperimentSummary | null;
  recent_experiments: ExperimentSummary[];
  nodes: ComputeNode[];
}

export interface EnergyOverviewResponse {
  methodology: string;
  disclaimer: string;
  is_simulated_estimate: boolean;
  cluster_parameters: {
    pue_factor: number;
    grid_carbon_g_per_kwh: number;
    enabled_nodes: number;
    combined_idle_power_watts: number;
    combined_max_power_watts: number;
  };
  equations: string[];
  node_power_profiles: {
    node_id: string;
    node_name: string;
    node_class: string;
    enabled: boolean;
    idle_power_watts: number;
    max_power_watts: number;
    dynamic_span_watts: number;
    watts_per_core: number;
  }[];
  latest_experiment_energy: EnergySummary | null;
  latest_experiment_nodes: NodeSimulationMetrics[];
}
