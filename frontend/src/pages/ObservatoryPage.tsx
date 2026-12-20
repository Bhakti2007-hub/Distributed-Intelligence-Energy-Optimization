import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiError } from '../services/api';
import type { CompareResponse, MultiRunPoint, SchedulingStrategy } from '../types/orbit';
import { Banner, LoadingPanel, SectionHeader } from '../components/common/Primitives';
import { STRATEGY_COLORS, STRATEGY_LABELS } from '../utils/format';

export const ObservatoryPage: React.FC = () => {
  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [multiRun, setMultiRun] = useState<MultiRunPoint[]>([]);
  const [selectedStrategy, setSelectedStrategy] = useState<SchedulingStrategy>('ml_intelligent');
  const [runsCount, setRunsCount] = useState(6);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = async (runs = runsCount) => {
    setError(null);
    setLoading(true);
    try {
      const [comp, mr] = await Promise.all([
        api.compareStrategies({ seed: 42 }),
        api.runMultiRun({ runs, base_seed: 42 }),
      ]);
      setComparison(comp);
      setMultiRun(mr);
      if (!comp.details.ml_intelligent && comp.best_energy_strategy) {
        setSelectedStrategy(comp.best_energy_strategy);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load observatory metrics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAnalytics(6);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (loading) return <LoadingPanel message="Computing multi-run observatory analytics..." />;
  if (error || !comparison) {
    return (
      <div className="space-y-4">
        <SectionHeader eyebrow="Performance Observatory" title="Analytical Telemetry" />
        <Banner tone="error" message={error || 'Unable to compute observatory charts.'} />
      </div>
    );
  }

  const detail = comparison.details[selectedStrategy] || Object.values(comparison.details)[0];
  const nodeUtilData = (detail?.node_metrics || [])
    .filter((n) => n.enabled)
    .map((n) => ({
      node: n.node_id,
      CPU: n.cpu_utilization_pct,
      Memory: n.memory_utilization_pct,
      Workloads: n.assigned_workloads,
    }));

  // Pivot multi-run points into per-run chart rows
  const byRun: Record<number, Record<string, number | string>> = {};
  multiRun.forEach((pt) => {
    if (!byRun[pt.run_index]) {
      byRun[pt.run_index] = { run: `R${pt.run_index}` };
    }
    byRun[pt.run_index][`${pt.strategy}_makespan`] = pt.makespan_s;
    byRun[pt.run_index][`${pt.strategy}_energy`] = pt.total_energy_wh;
  });
  const multiRunChart = Object.values(byRun);
  const strategiesPresent = Array.from(new Set(multiRun.map((p) => p.strategy)));

  const imbalanceCompare = comparison.rows
    .filter((r) => r.available)
    .map((r) => ({
      strategy: r.strategy_label.replace('First Come First Served', 'FCFS').replace('Node', '').trim(),
      Imbalance: r.load_imbalance_index,
      AvgExec: r.avg_execution_time_s,
    }));

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Performance Observatory"
        title="Multi-Run Analytics & Utilization"
        description="Inspect node utilization, workload balance, and scheduling stability across multiple deterministic seeds."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Inspect strategy"
              className="orbit-input font-mono-tech text-xs"
              value={selectedStrategy}
              onChange={(e) => setSelectedStrategy(e.target.value as SchedulingStrategy)}
            >
              {Object.keys(comparison.details).map((s) => (
                <option key={s} value={s}>
                  {STRATEGY_LABELS[s as SchedulingStrategy]}
                </option>
              ))}
            </select>
            <select
              aria-label="Number of runs"
              className="orbit-input font-mono-tech text-xs"
              value={runsCount}
              onChange={(e) => setRunsCount(Number(e.target.value))}
            >
              <option value={4}>4 runs</option>
              <option value={6}>6 runs</option>
              <option value={10}>10 runs</option>
            </select>
            <button
              type="button"
              onClick={() => void loadAnalytics(runsCount)}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#E7B65B]/45 text-[#E7B65B] font-mono-tech text-xs uppercase"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Re-run
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="orbit-panel p-5">
          <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
            CPU vs Memory Utilization by Node ({STRATEGY_LABELS[selectedStrategy]})
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={nodeUtilData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                <XAxis dataKey="node" stroke="#A99BB8" fontSize={11} />
                <YAxis stroke="#A99BB8" fontSize={11} domain={[0, 100]} unit="%" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#211A29',
                    borderColor: 'rgba(169,155,184,0.3)',
                    borderRadius: '8px',
                    fontSize: '12px',
                    color: '#E9E4EE',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="CPU" fill="#F07861" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Memory" fill="#E7B65B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="orbit-panel p-5">
          <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
            Load Imbalance Index Across Strategies (lower = balanced)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={imbalanceCompare}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                <XAxis dataKey="strategy" stroke="#A99BB8" fontSize={11} />
                <YAxis stroke="#A99BB8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#211A29',
                    borderColor: 'rgba(169,155,184,0.3)',
                    borderRadius: '8px',
                    fontSize: '12px',
                    color: '#E9E4EE',
                  }}
                />
                <Bar dataKey="Imbalance" fill="#E7B65B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="orbit-panel p-5">
          <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
            Makespan Across {runsCount} Reproducible Seeds (s)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={multiRunChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                <XAxis dataKey="run" stroke="#A99BB8" fontSize={11} />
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
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                {strategiesPresent.map((s) => (
                  <Line
                    key={s}
                    type="monotone"
                    dataKey={`${s}_makespan`}
                    name={STRATEGY_LABELS[s]}
                    stroke={STRATEGY_COLORS[s]}
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="orbit-panel p-5">
          <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
            Estimated Energy Across {runsCount} Reproducible Seeds (Wh)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={multiRunChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                <XAxis dataKey="run" stroke="#A99BB8" fontSize={11} />
                <YAxis stroke="#A99BB8" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#211A29',
                    borderColor: 'rgba(169,155,184,0.3)',
                    borderRadius: '8px',
                    fontSize: '12px',
                    color: '#E9E4EE',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                {strategiesPresent.map((s) => (
                  <Line
                    key={s}
                    type="monotone"
                    dataKey={`${s}_energy`}
                    name={STRATEGY_LABELS[s]}
                    stroke={STRATEGY_COLORS[s]}
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </motion.div>
  );
};
