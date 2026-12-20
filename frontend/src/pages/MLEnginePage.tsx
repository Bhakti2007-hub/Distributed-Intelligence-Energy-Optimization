import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { BrainCircuit, Sparkles } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiError } from '../services/api';
import type { MLModelStatus, MLPredictResponse, WorkloadType } from '../types/orbit';
import {
  Banner,
  LoadingPanel,
  MetricTile,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { fmtNum, WORKLOAD_TYPE_LABELS } from '../utils/format';

export const MLEnginePage: React.FC = () => {
  const [status, setStatus] = useState<MLModelStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [predicting, setPredicting] = useState(false);
  const [prediction, setPrediction] = useState<MLPredictResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [trainForm, setTrainForm] = useState({
    algorithm: 'random_forest' as 'random_forest' | 'gradient_boosting' | 'ridge',
    num_samples: 1800,
    test_size: 0.2,
    random_seed: 42,
    regenerate_dataset: true,
  });

  const [predForm, setPredForm] = useState({
    workload_type: 'model_training' as WorkloadType,
    cpu_demand_cores: 6,
    compute_units: 720,
    memory_gb: 24,
    input_size_mb: 1600,
    priority: 4,
  });

  const loadStatus = async () => {
    try {
      setError(null);
      const data = await api.getMLStatus();
      setStatus(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load ML model status.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStatus();
  }, []);

  const handleTrain = async (e: React.FormEvent) => {
    e.preventDefault();
    setTraining(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.trainMLModel(trainForm);
      setStatus(updated);
      setNotice(
        `Trained ${updated.algorithm} (${updated.model_id}) on ${updated.train_rows} train rows, ` +
          `evaluated on ${updated.test_rows} held-out test rows (R² = ${fmtNum(updated.metrics.r2, 4)}).`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'ML training failed.');
    } finally {
      setTraining(false);
    }
  };

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    setPredicting(true);
    setError(null);
    try {
      const res = await api.predictBestNode(predForm);
      setPrediction(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Prediction request failed.');
    } finally {
      setPredicting(false);
    }
  };

  if (loading) return <LoadingPanel message="Loading Scikit-learn ML Engine..." />;

  const baselineCompareData =
    status && status.trained
      ? [
          {
            metric: 'MAE (s)',
            Baseline: status.baseline_metrics.mae_s,
            Model: status.metrics.mae_s,
          },
          {
            metric: 'RMSE (s)',
            Baseline: status.baseline_metrics.rmse_s,
            Model: status.metrics.rmse_s,
          },
        ]
      : [];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Machine Learning Engine"
        title="Execution-Time Prediction Pipeline"
        description="Train Scikit-learn regressors with strict train/test separation, evaluate against a DummyRegressor baseline, and query live placement recommendations."
        actions={
          status?.trained ? (
            <StatusBadge tone="mint">Active: {status.model_id}</StatusBadge>
          ) : (
            <StatusBadge tone="amber">Untrained</StatusBadge>
          )
        }
      />

      <div className="space-y-5">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        {status?.trained && (
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricTile
              label="Held-Out Test R²"
              value={fmtNum(status.metrics.r2, 4)}
              sublabel={`vs baseline ${fmtNum(status.baseline_metrics.r2, 3)}`}
              accent="amber"
            />
            <MetricTile
              label="Test RMSE"
              value={fmtNum(status.metrics.rmse_s, 3)}
              unit="s"
              sublabel={`${fmtNum(status.improvement_vs_baseline.rmse_reduction_pct, 1)}% error reduction`}
              accent="mint"
            />
            <MetricTile
              label="Test MAE"
              value={fmtNum(status.metrics.mae_s, 3)}
              unit="s"
              sublabel={`MAPE ${fmtNum(status.metrics.mape_pct, 1)}%`}
              accent="coral"
            />
            <MetricTile
              label="Train / Test Split"
              value={`${status.train_rows} / ${status.test_rows}`}
              sublabel={`Dataset: ${status.dataset_rows} rows (seed ${status.random_seed})`}
            />
          </div>
        )}

        {/* Training Console */}
        <form onSubmit={handleTrain} className="orbit-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-sm font-semibold text-[#E9E4EE] inline-flex items-center gap-2">
              <BrainCircuit className="w-4 h-4 text-[#E7B65B]" />
              Train &amp; Evaluate Model
            </h2>
            <span className="font-mono-tech text-[10px] text-[#A99BB8]">
              Strict split BEFORE fitting StandardScaler + OneHotEncoder
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Algorithm
              <select
                className="orbit-input font-mono-tech"
                value={trainForm.algorithm}
                onChange={(e) =>
                  setTrainForm({
                    ...trainForm,
                    algorithm: e.target.value as 'random_forest' | 'gradient_boosting' | 'ridge',
                  })
                }
              >
                <option value="random_forest">Random Forest</option>
                <option value="gradient_boosting">Gradient Boosting</option>
                <option value="ridge">Ridge Regression</option>
              </select>
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Synthetic Samples
              <input
                type="number"
                min={200}
                max={20000}
                className="orbit-input font-mono-tech"
                value={trainForm.num_samples}
                onChange={(e) => setTrainForm({ ...trainForm, num_samples: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Test Fraction
              <input
                type="number"
                step="0.05"
                min={0.1}
                max={0.4}
                className="orbit-input font-mono-tech"
                value={trainForm.test_size}
                onChange={(e) => setTrainForm({ ...trainForm, test_size: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Random Seed
              <input
                type="number"
                min={0}
                className="orbit-input font-mono-tech"
                value={trainForm.random_seed}
                onChange={(e) => setTrainForm({ ...trainForm, random_seed: Number(e.target.value) })}
              />
            </label>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={training}
                className="w-full px-4 py-2 rounded-lg bg-[#E7B65B] text-[#17131D] font-mono-tech text-xs font-medium uppercase tracking-wider hover:bg-[#f0c77c] disabled:opacity-60"
              >
                {training ? 'Training...' : 'Train Pipeline'}
              </button>
            </div>
          </div>
          {status?.note && (
            <p className="text-[11px] font-mono-tech text-[#A99BB8]/85">{status.note}</p>
          )}
        </form>

        {/* Feature Importance + Baseline Error Comparison */}
        {status?.trained && (
          <div className="grid grid-cols-1 lg:grid-cols-5 gap-5">
            <div className="lg:col-span-3 orbit-panel p-5">
              <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
                Normalized Feature Importance ({status.algorithm})
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={status.feature_importance.slice(0, 10)}
                    layout="vertical"
                    margin={{ top: 4, right: 20, left: 20, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                    <XAxis type="number" stroke="#A99BB8" fontSize={11} />
                    <YAxis dataKey="label" type="category" width={145} stroke="#A99BB8" fontSize={10.5} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#211A29',
                        borderColor: 'rgba(169,155,184,0.3)',
                        borderRadius: '8px',
                        fontSize: '12px',
                        color: '#E9E4EE',
                      }}
                    />
                    <Bar dataKey="importance" name="Relative Weight" fill="#E7B65B" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-2 orbit-panel p-5">
              <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
                Error vs DummyRegressor Baseline
              </h3>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={baselineCompareData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                    <XAxis dataKey="metric" stroke="#A99BB8" fontSize={11} />
                    <YAxis stroke="#A99BB8" fontSize={11} unit="s" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#211A29',
                        borderColor: 'rgba(169,155,184,0.3)',
                        borderRadius: '8px',
                        fontSize: '12px',
                        color: '#E9E4EE',
                      }}
                    />
                    <Bar dataKey="Baseline" fill="#A99BB8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Model" fill="#F07861" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* Interactive Prediction Sandbox */}
        <div className="orbit-panel p-5 space-y-4">
          <h3 className="font-display text-sm font-semibold text-[#E9E4EE] inline-flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-[#F07861]" />
            Interactive Node Recommendation Query
          </h3>
          <form onSubmit={handlePredict} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1 lg:col-span-2">
              Workload Type
              <select
                className="orbit-input"
                value={predForm.workload_type}
                onChange={(e) => setPredForm({ ...predForm, workload_type: e.target.value as WorkloadType })}
              >
                {Object.entries(WORKLOAD_TYPE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              CPU (cores)
              <input
                type="number"
                step="0.5"
                min={0.5}
                className="orbit-input font-mono-tech"
                value={predForm.cpu_demand_cores}
                onChange={(e) => setPredForm({ ...predForm, cpu_demand_cores: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Memory (GB)
              <input
                type="number"
                min={1}
                className="orbit-input font-mono-tech"
                value={predForm.memory_gb}
                onChange={(e) => setPredForm({ ...predForm, memory_gb: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Compute Units
              <input
                type="number"
                min={10}
                className="orbit-input font-mono-tech"
                value={predForm.compute_units}
                onChange={(e) => setPredForm({ ...predForm, compute_units: Number(e.target.value) })}
              />
            </label>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={predicting || !status?.trained}
                className="w-full px-4 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-mono-tech text-xs font-medium uppercase disabled:opacity-50"
              >
                {predicting ? 'Scoring...' : 'Predict Node'}
              </button>
            </div>
          </form>

          {prediction && (
            <div className="overflow-x-auto pt-2">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase text-[#A99BB8]">
                  <tr>
                    <th className="px-4 py-2">Node</th>
                    <th className="px-4 py-2">Eligibility</th>
                    <th className="px-4 py-2 text-right">Pred Exec Time</th>
                    <th className="px-4 py-2 text-right">Est. Active Energy</th>
                    <th className="px-4 py-2 text-right">Composite Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(169,155,184,0.1)]">
                  {prediction.predictions.map((p) => (
                    <tr key={p.node_id} className={p.recommended ? 'bg-[#E7B65B]/10' : ''}>
                      <td className="px-4 py-2 font-mono-tech text-[#E9E4EE]">
                        {p.node_id} <span className="text-[#A99BB8] font-sans ml-1">{p.node_name}</span>
                        {p.recommended && (
                          <span className="ml-2">
                            <StatusBadge tone="amber">Recommended</StatusBadge>
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2 text-[#A99BB8]">
                        {p.eligible ? 'Eligible' : p.ineligible_reason}
                      </td>
                      <td className="px-4 py-2 text-right font-mono-tech">
                        {p.predicted_exec_time_s !== null ? `${fmtNum(p.predicted_exec_time_s, 2)} s` : '—'}
                      </td>
                      <td className="px-4 py-2 text-right font-mono-tech text-[#F07861]">
                        {p.predicted_energy_wh !== null ? `${fmtNum(p.predicted_energy_wh, 4)} Wh` : '—'}
                      </td>
                      <td className="px-4 py-2 text-right font-mono-tech">
                        {p.score !== null ? fmtNum(p.score, 2) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
};
