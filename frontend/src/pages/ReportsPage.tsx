import React, { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Download, FileSpreadsheet, FileText, Plus, Trash2 } from 'lucide-react';
import { api, ApiError } from '../services/api';
import type { ExperimentDetail, ExperimentSummary, SchedulingStrategy } from '../types/orbit';
import {
  Banner,
  EmptyState,
  LoadingPanel,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { downloadUrl, fmtDate, fmtNum, STRATEGY_LABELS } from '../utils/format';

export const ReportsPage: React.FC = () => {
  const [experiments, setExperiments] = useState<ExperimentSummary[]>([]);
  const [selected, setSelected] = useState<ExperimentDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [form, setForm] = useState({
    name: '',
    description: '',
    strategy: 'ml_intelligent' as SchedulingStrategy,
    seed: 42,
    include_comparison: true,
  });

  const loadExperiments = useCallback(async () => {
    try {
      setError(null);
      const rows = await api.listExperiments(50);
      setExperiments(rows);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load experiment history.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadExperiments();
  }, [loadExperiments]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.name.trim().length < 2) {
      setError('Please enter a descriptive experiment name.');
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const saved = await api.saveExperiment({
        ...form,
        name: form.name.trim(),
      });
      setSelected(saved);
      setForm((prev) => ({ ...prev, name: '', description: '' }));
      setNotice(`Saved experiment "${saved.name}" (${saved.id}) with CSV & PDF reports ready.`);
      await loadExperiments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save experiment.');
    } finally {
      setSaving(false);
    }
  };

  const handleInspect = async (id: string) => {
    setError(null);
    try {
      const detail = await api.getExperiment(id);
      setSelected(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load experiment details.');
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await api.deleteExperiment(id);
      if (selected?.id === id) setSelected(null);
      setNotice(`Deleted experiment ${id}.`);
      await loadExperiments();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to delete experiment.');
    }
  };

  if (loading) return <LoadingPanel message="Loading experiment archive..." />;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Experiment Reports"
        title="Archive & Exportable Reports"
        description="Persist complete experiment snapshots with strategy comparisons and export reproducible CSV or PDF reports."
      />

      <div className="space-y-5">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        <form onSubmit={handleSave} className="orbit-panel p-5 space-y-4">
          <div className="font-display text-sm font-semibold text-[#E9E4EE]">
            Save New Experiment Snapshot
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1 lg:col-span-2">
              Experiment Name
              <input
                required
                minLength={2}
                placeholder="e.g., Baseline vs ML Energy Evaluation"
                className="orbit-input"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Primary Strategy
              <select
                className="orbit-input font-mono-tech"
                value={form.strategy}
                onChange={(e) => setForm({ ...form, strategy: e.target.value as SchedulingStrategy })}
              >
                <option value="round_robin">Round Robin</option>
                <option value="fcfs">FCFS</option>
                <option value="least_loaded">Least Loaded</option>
                <option value="ml_intelligent">ML Intelligent</option>
              </select>
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Seed
              <input
                type="number"
                className="orbit-input font-mono-tech"
                value={form.seed}
                onChange={(e) => setForm({ ...form, seed: Number(e.target.value) })}
              />
            </label>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={saving}
                className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-mono-tech text-xs font-medium uppercase hover:bg-[#f48b76] disabled:opacity-60"
              >
                <Plus className="w-3.5 h-3.5" />
                {saving ? 'Saving...' : 'Save Run'}
              </button>
            </div>
          </div>
          <label className="text-xs text-[#A99BB8] flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.include_comparison}
              onChange={(e) => setForm({ ...form, include_comparison: e.target.checked })}
              className="accent-[#E7B65B]"
            />
            Include full 4-strategy comparison table inside exported CSV/PDF report
          </label>
        </form>

        {experiments.length === 0 ? (
          <EmptyState
            title="No Saved Experiments Yet"
            description="Create a snapshot above or run a simulation from Mission Control."
          />
        ) : (
          <div className="orbit-panel overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8]">
                  <tr>
                    <th className="px-5 py-3">Experiment</th>
                    <th className="px-3 py-3">Strategy</th>
                    <th className="px-3 py-3 text-right">Seed</th>
                    <th className="px-3 py-3 text-right">Makespan</th>
                    <th className="px-3 py-3 text-right">Est. Energy</th>
                    <th className="px-3 py-3 text-right">Recorded</th>
                    <th className="px-5 py-3 text-right">Exports</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(169,155,184,0.1)]">
                  {experiments.map((exp) => (
                    <tr
                      key={exp.id}
                      onClick={() => void handleInspect(exp.id)}
                      className={`cursor-pointer transition-colors ${
                        selected?.id === exp.id ? 'bg-[#30263A]/70' : 'hover:bg-[#30263A]/30'
                      }`}
                    >
                      <td className="px-5 py-3">
                        <div className="font-medium text-[#E9E4EE]">{exp.name}</div>
                        <div className="font-mono-tech text-[10px] text-[#A99BB8]">{exp.id}</div>
                      </td>
                      <td className="px-3 py-3 font-mono-tech text-[#E7B65B]">
                        {STRATEGY_LABELS[exp.strategy as SchedulingStrategy] || exp.strategy}
                      </td>
                      <td className="px-3 py-3 text-right font-mono-tech">{exp.seed}</td>
                      <td className="px-3 py-3 text-right font-mono-tech">{fmtNum(exp.makespan_s, 2)} s</td>
                      <td className="px-3 py-3 text-right font-mono-tech text-[#F07861]">
                        {fmtNum(exp.total_energy_wh, 4)} Wh
                      </td>
                      <td className="px-3 py-3 text-right font-mono-tech text-[#A99BB8]">
                        {fmtDate(exp.created_at)}
                      </td>
                      <td
                        className="px-5 py-3 text-right whitespace-nowrap"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => downloadUrl(api.getCsvReportUrl(exp.id), `orbit-${exp.id}.csv`)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[rgba(169,155,184,0.25)] text-[#E9E4EE] hover:bg-[#30263A] font-mono-tech text-[10px]"
                            title="Download CSV report"
                          >
                            <FileSpreadsheet className="w-3 h-3 text-[#7FD1AE]" />
                            CSV
                          </button>
                          <button
                            type="button"
                            onClick={() => downloadUrl(api.getPdfReportUrl(exp.id), `orbit-${exp.id}.pdf`)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded border border-[#E7B65B]/40 text-[#E7B65B] hover:bg-[#E7B65B]/12 font-mono-tech text-[10px]"
                            title="Download PDF report"
                          >
                            <FileText className="w-3 h-3" />
                            PDF
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDelete(exp.id)}
                            className="p-1 text-[#A99BB8] hover:text-[#F07861]"
                            aria-label={`Delete experiment ${exp.id}`}
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Selected Experiment Detail Drawer */}
        {selected && (
          <div className="orbit-panel p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#E7B65B]">
                  Experiment Detail · {selected.id}
                </div>
                <h3 className="font-display text-lg font-semibold text-[#E9E4EE] mt-0.5">
                  {selected.name}
                </h3>
                {selected.description && (
                  <p className="text-xs text-[#A99BB8] mt-1">{selected.description}</p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => downloadUrl(api.getCsvReportUrl(selected.id), `orbit-${selected.id}.csv`)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[rgba(169,155,184,0.28)] text-xs font-mono-tech text-[#E9E4EE] hover:bg-[#30263A]"
                >
                  <Download className="w-3.5 h-3.5" />
                  Export CSV
                </button>
                <button
                  type="button"
                  onClick={() => downloadUrl(api.getPdfReportUrl(selected.id), `orbit-${selected.id}.pdf`)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#E7B65B] text-[#17131D] text-xs font-mono-tech font-medium"
                >
                  <Download className="w-3.5 h-3.5" />
                  Export PDF
                </button>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase text-[#A99BB8]">
                  <tr>
                    <th className="px-4 py-2">Workload</th>
                    <th className="px-3 py-2">Node</th>
                    <th className="px-3 py-2 text-right">Start (s)</th>
                    <th className="px-3 py-2 text-right">Exec (s)</th>
                    <th className="px-3 py-2 text-right">Est. Energy</th>
                    <th className="px-4 py-2 text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(169,155,184,0.08)]">
                  {selected.assignments.map((a) => (
                    <tr key={a.workload_id}>
                      <td className="px-4 py-2 text-[#E9E4EE]">
                        {a.workload_name}
                        <span className="ml-1.5 font-mono-tech text-[10px] text-[#A99BB8]">{a.workload_id}</span>
                      </td>
                      <td className="px-3 py-2 font-mono-tech text-[#E7B65B]">{a.node_id || 'UNASSIGNED'}</td>
                      <td className="px-3 py-2 text-right font-mono-tech">{fmtNum(a.start_time_s, 2)}</td>
                      <td className="px-3 py-2 text-right font-mono-tech">{fmtNum(a.execution_time_s, 2)}</td>
                      <td className="px-3 py-2 text-right font-mono-tech text-[#F07861]">
                        {fmtNum(a.estimated_energy_wh, 4)} Wh
                      </td>
                      <td className="px-4 py-2 text-right">
                        <StatusBadge tone={a.status === 'completed' ? 'mint' : 'danger'}>
                          {a.status}
                        </StatusBadge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </motion.div>
  );
};
