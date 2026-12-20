import type { NodeClass, SchedulingStrategy, WorkloadType } from '../types/orbit';

export const STRATEGY_LABELS: Record<SchedulingStrategy, string> = {
  round_robin: 'Round Robin',
  fcfs: 'First Come First Served',
  least_loaded: 'Least Loaded Node',
  ml_intelligent: 'ML Intelligent',
};

export const STRATEGY_COLORS: Record<SchedulingStrategy, string> = {
  round_robin: '#A99BB8',
  fcfs: '#807094',
  least_loaded: '#F07861',
  ml_intelligent: '#E7B65B',
};

export const WORKLOAD_TYPE_LABELS: Record<WorkloadType, string> = {
  matrix_multiplication: 'Matrix Multiply',
  data_preprocessing: 'Data ETL',
  model_training: 'Model Training',
  batch_inference: 'Batch Inference',
  scientific_analysis: 'Scientific Analysis',
};

export const NODE_CLASS_LABELS: Record<NodeClass, string> = {
  compute_optimized: 'Compute',
  memory_optimized: 'Memory',
  balanced: 'Balanced',
  eco_efficiency: 'Eco',
};

export const NODE_CLASS_COLORS: Record<NodeClass, string> = {
  compute_optimized: '#F07861',
  memory_optimized: '#E7B65B',
  balanced: '#C9BBD8',
  eco_efficiency: '#7FD1AE',
};

export function fmtNum(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  return val.toFixed(digits);
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export function downloadUrl(url: string, filename: string): void {
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
}
