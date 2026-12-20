import type {
  CSVImportResult,
  ClusterConfig,
  CompareResponse,
  ComputeNode,
  EnergyOverviewResponse,
  ExperimentDetail,
  ExperimentSummary,
  MLModelStatus,
  MLPredictResponse,
  MissionControlOverview,
  MultiRunPoint,
  NodeCreatePayload,
  SchedulingStrategy,
  SimulationResult,
  Workload,
  WorkloadCreatePayload,
  WorkloadTemplate,
  WorkloadType,
} from '../types/orbit';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = 'api_error') {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      headers: {
        ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
        ...options?.headers,
      },
    });
  } catch {
    throw new ApiError(
      'Unable to reach the ORBIT backend server. Ensure FastAPI is running on port 8001.',
      0,
      'network_error',
    );
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = 'http_error';
    try {
      const payload = await response.json();
      if (payload?.error?.message) {
        message = payload.error.message;
        code = payload.error.code || code;
      } else if (typeof payload?.detail === 'string') {
        message = payload.detail;
      } else if (Array.isArray(payload?.detail) && payload.detail[0]?.msg) {
        message = payload.detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(1).join('.')}: ${d.msg}`).join('; ');
      }
    } catch {
      // Keep fallback message
    }
    throw new ApiError(message, response.status, code);
  }

  return response.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<{ status: string; version: string; dask_available: boolean }>('/health'),
  getOverview: () => request<MissionControlOverview>('/overview'),

  getClusterConfig: () => request<ClusterConfig>('/cluster/config'),
  updateClusterConfig: (payload: Partial<ClusterConfig>) =>
    request<ClusterConfig>('/cluster/config', { method: 'PUT', body: JSON.stringify(payload) }),

  listNodes: () => request<ComputeNode[]>('/nodes'),
  createNode: (payload: NodeCreatePayload) =>
    request<ComputeNode>('/nodes', { method: 'POST', body: JSON.stringify(payload) }),
  updateNode: (id: string, payload: Partial<ComputeNode>) =>
    request<ComputeNode>(`/nodes/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteNode: (id: string) =>
    request<{ deleted: string }>(`/nodes/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  getWorkloadTemplates: () => request<WorkloadTemplate[]>('/workloads/templates'),
  listWorkloads: (params?: { status?: string; workload_type?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.workload_type) qs.set('workload_type', params.workload_type);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<Workload[]>(`/workloads${suffix}`);
  },
  createWorkload: (payload: WorkloadCreatePayload) =>
    request<Workload>('/workloads', { method: 'POST', body: JSON.stringify(payload) }),
  deleteWorkload: (id: string) =>
    request<{ deleted: string }>(`/workloads/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  importWorkloadsCSV: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return request<CSVImportResult>('/workloads/import-csv', { method: 'POST', body: fd });
  },

  runSimulation: (payload: {
    strategy: SchedulingStrategy;
    seed?: number;
    persist_experiment?: boolean;
    update_live_state?: boolean;
    experiment_name?: string;
    description?: string;
    use_dask?: boolean;
  }) => request<SimulationResult>('/simulations/run', { method: 'POST', body: JSON.stringify(payload) }),

  compareStrategies: (payload: {
    strategies?: SchedulingStrategy[];
    seed?: number;
    persist_experiment?: boolean;
    experiment_name?: string;
  }) => request<CompareResponse>('/simulations/compare', { method: 'POST', body: JSON.stringify(payload) }),

  runMultiRun: (payload: { runs: number; base_seed: number; strategies?: SchedulingStrategy[] }) =>
    request<MultiRunPoint[]>('/simulations/multi-run', { method: 'POST', body: JSON.stringify(payload) }),

  resetSimulation: (restoreDefaults = false) =>
    request<{ status: string; restored_defaults: boolean }>(
      `/simulations/reset?restore_defaults=${restoreDefaults}`,
      { method: 'POST' },
    ),

  getMLStatus: () => request<MLModelStatus>('/ml/status'),
  trainMLModel: (payload: {
    num_samples: number;
    test_size: number;
    random_seed: number;
    algorithm: 'random_forest' | 'gradient_boosting' | 'ridge';
    regenerate_dataset: boolean;
  }) => request<MLModelStatus>('/ml/train', { method: 'POST', body: JSON.stringify(payload) }),
  predictBestNode: (payload: {
    workload_id?: string;
    workload_type?: WorkloadType;
    cpu_demand_cores?: number;
    compute_units?: number;
    memory_gb?: number;
    input_size_mb?: number;
    priority?: number;
    deadline_seconds?: number;
  }) => request<MLPredictResponse>('/ml/predict', { method: 'POST', body: JSON.stringify(payload) }),

  getEnergySummary: () => request<EnergyOverviewResponse>('/energy/summary'),

  listExperiments: (limit = 30) => request<ExperimentSummary[]>(`/experiments?limit=${limit}`),
  getExperiment: (id: string) => request<ExperimentDetail>(`/experiments/${encodeURIComponent(id)}`),
  saveExperiment: (payload: {
    name: string;
    description?: string;
    strategy: SchedulingStrategy;
    seed?: number;
    include_comparison?: boolean;
  }) => request<ExperimentDetail>('/experiments', { method: 'POST', body: JSON.stringify(payload) }),
  deleteExperiment: (id: string) =>
    request<{ deleted: string }>(`/experiments/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  getCsvReportUrl: (id: string) => `${API_BASE}/experiments/${encodeURIComponent(id)}/report/csv`,
  getPdfReportUrl: (id: string) => `${API_BASE}/experiments/${encodeURIComponent(id)}/report/pdf`,
};
