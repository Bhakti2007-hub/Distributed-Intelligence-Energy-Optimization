import React, { useCallback, useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import { Plus, Trash2, Upload } from 'lucide-react';
import { api, ApiError } from '../services/api';
import type { Workload, WorkloadTemplate, WorkloadType } from '../types/orbit';
import {
  Banner,
  EmptyState,
  LoadingPanel,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { fmtNum, WORKLOAD_TYPE_LABELS } from '../utils/format';

export const WorkloadsPage: React.FC = () => {
  const [workloads, setWorkloads] = useState<Workload[]>([]);
  const [templates, setTemplates] = useState<WorkloadTemplate[]>([]);
  const [filterType, setFilterType] = useState<string>('');
  const [filterStatus, setFilterStatus] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [form, setForm] = useState({
    name: '',
    workload_type: 'matrix_multiplication' as WorkloadType,
    cpu_demand_cores: 4,
    compute_units: 420,
    memory_gb: 12,
    input_size_mb: 512,
    priority: 3,
    deadline_seconds: 90,
  });

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [wls, tmps] = await Promise.all([
        api.listWorkloads({
          status: filterStatus || undefined,
          workload_type: filterType || undefined,
        }),
        api.getWorkloadTemplates(),
      ]);
      setWorkloads(wls);
      setTemplates(tmps);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load workloads.');
    } finally {
      setLoading(false);
    }
  }, [filterStatus, filterType]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const applyTemplate = (t: WorkloadTemplate) => {
    setForm({
      name: t.name,
      workload_type: t.workload_type,
      cpu_demand_cores: t.cpu_demand_cores,
      compute_units: t.compute_units,
      memory_gb: t.memory_gb,
      input_size_mb: t.input_size_mb,
      priority: t.priority,
      deadline_seconds: t.deadline_seconds,
    });
    setNotice(`Loaded template "${t.name}". Adjust values or submit to queue.`);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (form.name.trim().length < 2) {
      setError('Workload name must be at least 2 characters.');
      return;
    }
    try {
      const created = await api.createWorkload({ ...form, name: form.name.trim() });
      setNotice(`Queued workload ${created.id} (${created.name}).`);
      setForm((prev) => ({ ...prev, name: '' }));
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create workload.');
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await api.deleteWorkload(id);
      setNotice(`Deleted workload ${id}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to delete workload.');
    }
  };

  const handleCSVUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setNotice(null);
    try {
      const res = await api.importWorkloadsCSV(file);
      const errDetail =
        res.rejected_count > 0
          ? ` (${res.rejected_count} rejected: ${res.errors.slice(0, 2).map((x) => `row ${x.row}: ${x.error}`).join('; ')})`
          : '';
      setNotice(`CSV import finished: ${res.imported_count} imported${errDetail}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'CSV import failed.');
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  if (loading) return <LoadingPanel message="Loading Workload Studio..." />;

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Workload Studio"
        title="Computational Workload Queue"
        description="Author custom workloads, instantiate scientific templates, or bulk-import validated CSV batches."
        actions={
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={handleCSVUpload}
              className="hidden"
              aria-label="Import workloads CSV file"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-[#E7B65B]/45 text-[#E7B65B] hover:bg-[#E7B65B]/12 font-mono-tech text-xs uppercase tracking-wider"
            >
              <Upload className="w-3.5 h-3.5" />
              Import CSV
            </button>
          </>
        }
      />

      <div className="space-y-5">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        {/* Templates strip */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {templates.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => applyTemplate(t)}
              className="orbit-panel p-3.5 text-left hover:border-[#F07861]/55 transition-colors group"
            >
              <div className="font-mono-tech text-[10px] uppercase tracking-wider text-[#E7B65B] mb-1">
                {WORKLOAD_TYPE_LABELS[t.workload_type]}
              </div>
              <div className="font-display text-sm font-medium text-[#E9E4EE] group-hover:text-[#F07861] transition-colors">
                {t.name}
              </div>
              <div className="font-mono-tech text-[10px] text-[#A99BB8] mt-1.5">
                {t.cpu_demand_cores}c · {t.memory_gb}G · P{t.priority}
              </div>
            </button>
          ))}
        </div>

        {/* Create Form */}
        <form onSubmit={handleCreate} className="orbit-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-sm font-semibold text-[#E9E4EE]">Create New Workload</h2>
            <span className="font-mono-tech text-[10px] text-[#A99BB8]">
              CSV columns: name, workload_type, cpu_demand_cores, compute_units, memory_gb, input_size_mb, priority, deadline_seconds
            </span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1 lg:col-span-2">
              Workload Name
              <input
                required
                minLength={2}
                placeholder="e.g., Sparse Eigenvalue Solver"
                className="orbit-input"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Workload Type
              <select
                className="orbit-input"
                value={form.workload_type}
                onChange={(e) => setForm({ ...form, workload_type: e.target.value as WorkloadType })}
              >
                {Object.entries(WORKLOAD_TYPE_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Priority (1–5)
              <input
                type="number"
                min={1}
                max={5}
                className="orbit-input font-mono-tech"
                value={form.priority}
                onChange={(e) => setForm({ ...form, priority: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              CPU Demand (cores)
              <input
                type="number"
                step="0.5"
                min={0.5}
                max={128}
                className="orbit-input font-mono-tech"
                value={form.cpu_demand_cores}
                onChange={(e) => setForm({ ...form, cpu_demand_cores: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Compute Units
              <input
                type="number"
                min={10}
                max={100000}
                className="orbit-input font-mono-tech"
                value={form.compute_units}
                onChange={(e) => setForm({ ...form, compute_units: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Memory (GB)
              <input
                type="number"
                step="0.5"
                min={0.5}
                max={1024}
                className="orbit-input font-mono-tech"
                value={form.memory_gb}
                onChange={(e) => setForm({ ...form, memory_gb: Number(e.target.value) })}
              />
            </label>
            <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
              Input Size (MB) / Deadline (s)
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  min={1}
                  aria-label="Input size MB"
                  className="orbit-input font-mono-tech"
                  value={form.input_size_mb}
                  onChange={(e) => setForm({ ...form, input_size_mb: Number(e.target.value) })}
                />
                <input
                  type="number"
                  min={1}
                  aria-label="Deadline seconds"
                  className="orbit-input font-mono-tech"
                  value={form.deadline_seconds}
                  onChange={(e) => setForm({ ...form, deadline_seconds: Number(e.target.value) })}
                />
              </div>
            </label>
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-mono-tech text-xs font-medium uppercase tracking-wider hover:bg-[#f48b76]"
            >
              <Plus className="w-3.5 h-3.5" />
              Queue Workload
            </button>
          </div>
        </form>

        {/* Filters */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="font-mono-tech text-xs text-[#A99BB8]">
            {workloads.length} workload{workloads.length === 1 ? '' : 's'} shown
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              aria-label="Filter by workload type"
              className="orbit-input text-xs font-mono-tech"
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
            >
              <option value="">All Types</option>
              {Object.entries(WORKLOAD_TYPE_LABELS).map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by status"
              className="orbit-input text-xs font-mono-tech"
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="completed">Completed</option>
              <option value="unassignable">Unassignable</option>
            </select>
          </div>
        </div>

        {/* Distinctive Workload Cards */}
        {workloads.length === 0 ? (
          <EmptyState
            title="No Workloads Found"
            description="Adjust filters, click a template above, or submit a new computational workload."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {workloads.map((wl) => {
              const statusTone =
                wl.status === 'completed'
                  ? 'mint'
                  : wl.status === 'unassignable'
                    ? 'danger'
                    : 'amber';
              return (
                <div
                  key={wl.id}
                  className="orbit-panel p-4 flex flex-col justify-between gap-3 hover:border-[rgba(169,155,184,0.34)] transition-colors"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-1.5">
                      <span className="font-mono-tech text-[10px] text-[#A99BB8]">
                        {wl.id} {wl.is_demo ? '· DEMO' : ''}
                      </span>
                      <StatusBadge tone={statusTone}>{wl.status}</StatusBadge>
                    </div>
                    <h3 className="font-display text-base font-medium text-[#E9E4EE]">{wl.name}</h3>
                    <div className="font-mono-tech text-[11px] text-[#E7B65B] mt-0.5">
                      {WORKLOAD_TYPE_LABELS[wl.workload_type] || wl.workload_type} · Priority P{wl.priority}
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2 font-mono-tech text-[11px] bg-[#17131D] rounded-lg p-2.5 border border-[rgba(169,155,184,0.1)]">
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">CPU</div>
                      <div>{wl.cpu_demand_cores}c</div>
                    </div>
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">MEM</div>
                      <div>{wl.memory_gb}G</div>
                    </div>
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">UNITS</div>
                      <div>{Math.round(wl.compute_units)}</div>
                    </div>
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">PAYLOAD</div>
                      <div>{Math.round(wl.input_size_mb)}MB</div>
                    </div>
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">DEADLINE</div>
                      <div>{wl.deadline_seconds}s</div>
                    </div>
                    <div>
                      <div className="text-[9px] text-[#A99BB8]">NODE</div>
                      <div className="text-[#F07861]">{wl.assigned_node_id || '—'}</div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[11px] font-mono-tech text-[#A99BB8]">
                    <span>
                      {wl.estimated_exec_time_s
                        ? `${fmtNum(wl.estimated_exec_time_s, 1)}s · ${fmtNum(wl.estimated_energy_wh, 3)} Wh`
                        : 'Awaiting scheduling'}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleDelete(wl.id)}
                      className="text-[#A99BB8] hover:text-[#F07861] transition-colors"
                      aria-label={`Delete workload ${wl.id}`}
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </motion.div>
  );
};
