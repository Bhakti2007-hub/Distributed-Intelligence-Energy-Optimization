import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Award, Play, RefreshCw } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiError } from '../services/api';
import type { CompareResponse, SchedulingStrategy, SimulationResult } from '../types/orbit';
import {
  Banner,
  LoadingPanel,
  MetricTile,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { fmtNum, STRATEGY_COLORS, STRATEGY_LABELS } from '../utils/format';

export const SchedulingLabPage: React.FC = () => {
  const [seed, setSeed] = useState(42);
  const [useDask, setUseDask] = useState(false);
  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [activeStrategy, setActiveStrategy] = useState<SchedulingStrategy>('ml_intelligent');
  const [singleRun, setSingleRun] = useState<SimulationResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const runComparison = async (runSeed = seed, save = false) => {
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      const data = await api.compareStrategies({
        seed: runSeed,
        persist_experiment: save,
        experiment_name: save ? `4-Strategy Benchmark (seed ${runSeed})` : undefined,
      });
      setComparison(data);
      const preferred =
        data.details.ml_intelligent
          ? 'ml_intelligent'
          : (data.best_energy_strategy || 'least_loaded');
      setActiveStrategy(preferred);
      if (save) {
        setNotice('Saved benchmark comparison snapshot to Experiment Reports.');
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to run scheduling comparison.');
    } finally {
      setRunning(false);
      setLoading(false);
    }
  };

  useEffect(() => {
    void runComparison(42, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRunSingle = async () => {
    setRunning(true);
    setError(null);
    setNotice(null);
    try {
      const res = await api.runSimulation({
        strategy: activeStrategy,
        seed,
        persist_experiment: true,
        update_live_state: true,
        use_dask: useDask,
      });
      setSingleRun(res);
      setNotice(
        `Applied ${res.strategy_label} to live cluster state (${res.execution_mode}${
          res.dask_status?.executed ? ' · Dask kernels verified' : ''
        }).`,
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to execute strategy.');
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <LoadingPanel message="Executing 4-strategy reproducible benchmark..." />;

  const detail = singleRun?.strategy === activeStrategy ? singleRun : comparison?.details[activeStrategy];
  const chartData = (comparison?.rows || [])
    .filter((r) => r.available)
    .map((r) => ({
      strategy: r.strategy,
      name: r.strategy_label.replace('First Come First Served', 'FCFS').replace('Node', '').trim(),
      makespan_s: r.makespan_s,
      total_energy_wh: r.total_energy_wh,
      load_imbalance: r.load_imbalance_index,
    }));

  // Group assignments by node for Gantt timeline
  const timelineByNode: Record<string, { node_id: string; items: NonNullable<typeof detail>['assignments'] }> = {};
  if (detail) {
    detail.node_metrics
      .filter((nm) => nm.enabled)
      .forEach((nm) => {
        timelineByNode[nm.node_id] = { node_id: nm.node_id, items: [] };
      });
    detail.assignments
      .filter((a) => a.node_id && timelineByNode[a.node_id])
      .forEach((a) => {
        timelineByNode[a.node_id!].items.push(a);
      });
  }
  const maxEnd = Math.max(detail?.makespan_s || 1, 1);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Intelligent Scheduling Laboratory"
        title="Algorithm Comparison & Trace"
        description="Reproducibly compare Round Robin, FCFS, Least Loaded, and ML-Based Intelligent Scheduling under identical constraints and seed."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-1.5 text-xs font-mono-tech text-[#A99BB8]">
              SEED
              <input
                type="number"
                className="orbit-input w-20 font-mono-tech py-1.5"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
              />
            </label>
            <label className="inline-flex items-center gap-1.5 text-xs font-mono-tech text-[#A99BB8] px-2">
              <input
                type="checkbox"
                checked={useDask}
                onChange={(e) => setUseDask(e.target.checked)}
                className="accent-[#F07861]"
              />
              Dask Verify
            </label>
            <button
              type="button"
              onClick={() => void runComparison(seed, false)}
              disabled={running}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#E7B65B]/45 text-[#E7B65B] hover:bg-[#E7B65B]/10 font-mono-tech text-xs uppercase"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${running ? 'animate-spin' : ''}`} />
              Compare All
            </button>
            <button
              type="button"
              onClick={handleRunSingle}
              disabled={running}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-mono-tech text-xs font-medium uppercase hover:bg-[#f48b76]"
            >
              <Play className="w-3.5 h-3.5" />
              Apply {STRATEGY_LABELS[activeStrategy]}
            </button>
          </div>
        }
      />

      <div className="space-y-5">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        {comparison && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <MetricTile
              label="Lowest Makespan"
              value={comparison.best_makespan_strategy ? STRATEGY_LABELS[comparison.best_makespan_strategy] : '—'}
              sublabel="Fastest total batch completion"
              accent="amber"
              icon={<Award className="w-4 h-4" />}
            />
            <MetricTile
              label="Lowest Est. Energy"
              value={comparison.best_energy_strategy ? STRATEGY_LABELS[comparison.best_energy_strategy] : '—'}
              sublabel="Best simulated Wh efficiency"
              accent="mint"
              icon={<Award className="w-4 h-4" />}
            />
            <MetricTile
              label="Best Load Balance"
              value={comparison.best_balance_strategy ? STRATEGY_LABELS[comparison.best_balance_strategy] : '—'}
              sublabel="Lowest busy-time coefficient of variation"
              accent="coral"
              icon={<Award className="w-4 h-4" />}
            />
          </div>
        )}

        {/* Comparison Table */}
        {comparison && (
          <div className="orbit-panel overflow-hidden">
            <div className="px-5 py-3 border-b border-[rgba(169,155,184,0.14)] flex items-center justify-between">
              <span className="font-display text-sm font-semibold text-[#E9E4EE]">
                Benchmark Matrix (Seed {comparison.seed} · {comparison.workload_count} workloads · {comparison.enabled_node_count} nodes)
              </span>
              <button
                type="button"
                onClick={() => void runComparison(seed, true)}
                className="font-mono-tech text-[11px] text-[#E7B65B] hover:underline"
              >
                Save Snapshot to Reports
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8]">
                  <tr>
                    <th className="px-5 py-2.5">Algorithm</th>
                    <th className="px-3 py-2.5 text-right">Completed</th>
                    <th className="px-3 py-2.5 text-right">Makespan (s)</th>
                    <th className="px-3 py-2.5 text-right">Avg Exec (s)</th>
                    <th className="px-3 py-2.5 text-right">CPU Util</th>
                    <th className="px-3 py-2.5 text-right">Imbalance</th>
                    <th className="px-3 py-2.5 text-right">Est. Energy</th>
                    <th className="px-5 py-2.5 text-right">Deadlines</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(169,155,184,0.1)]">
                  {comparison.rows.map((row) => {
                    const isSelected = activeStrategy === row.strategy;
                    return (
                      <tr
                        key={row.strategy}
                        onClick={() => row.available && setActiveStrategy(row.strategy)}
                        className={`cursor-pointer transition-colors ${
                          isSelected ? 'bg-[#30263A]/70' : 'hover:bg-[#30263A]/30'
                        }`}
                      >
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <span
                              className="w-2.5 h-2.5 rounded-full"
                              style={{ backgroundColor: STRATEGY_COLORS[row.strategy] }}
                            />
                            <span className="font-medium text-[#E9E4EE]">{row.strategy_label}</span>
                            {!row.available && <StatusBadge tone="amber">Unavailable</StatusBadge>}
                            {row.strategy === comparison.best_energy_strategy && (
                              <StatusBadge tone="mint">Top Energy</StatusBadge>
                            )}
                          </div>
                          {row.note && <div className="text-[11px] text-[#A99BB8] mt-0.5">{row.note}</div>}
                        </td>
                        <td className="px-3 py-3 text-right font-mono-tech">
                          {row.completed_count}/{row.completed_count + row.unassignable_count}
                        </td>
                        <td className="px-3 py-3 text-right font-mono-tech">{fmtNum(row.makespan_s, 2)}</td>
                        <td className="px-3 py-3 text-right font-mono-tech">{fmtNum(row.avg_execution_time_s, 2)}</td>
                        <td className="px-3 py-3 text-right font-mono-tech">{fmtNum(row.avg_cpu_utilization_pct, 1)}%</td>
                        <td className="px-3 py-3 text-right font-mono-tech">{fmtNum(row.load_imbalance_index, 3)}</td>
                        <td className="px-3 py-3 text-right font-mono-tech text-[#F07861]">
                          {fmtNum(row.total_energy_wh, 4)} Wh
                        </td>
                        <td className="px-5 py-3 text-right font-mono-tech">
                          {fmtNum(row.deadline_met_rate * 100, 0)}%
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Side-by-side comparison charts */}
        {chartData.length > 0 && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="orbit-panel p-5">
              <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
                Makespan Comparison (seconds — lower is faster)
              </h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                    <XAxis dataKey="name" stroke="#A99BB8" fontSize={11} />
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
                    <Bar dataKey="makespan_s" name="Makespan (s)" radius={[4, 4, 0, 0]}>
                      {chartData.map((d) => (
                        <Cell key={d.strategy} fill={STRATEGY_COLORS[d.strategy]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="orbit-panel p-5">
              <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
                Estimated Energy Consumption (Wh — lower is better)
              </h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                    <XAxis dataKey="name" stroke="#A99BB8" fontSize={11} />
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
                    <Bar dataKey="total_energy_wh" name="Est. Energy (Wh)" radius={[4, 4, 0, 0]}>
                      {chartData.map((d) => (
                        <Cell key={d.strategy} fill={STRATEGY_COLORS[d.strategy]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )}

        {/* Execution Gantt Timeline for Selected Strategy */}
        {detail && (
          <div className="orbit-panel p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-display text-sm font-semibold text-[#E9E4EE]">
                  Node Execution Timeline — {detail.strategy_label}
                </h3>
                <p className="text-xs text-[#A99BB8]">
                  Hover bars to inspect simulated workload durations, transfer overhead, and placement rationale.
                </p>
              </div>
              <span className="font-mono-tech text-xs text-[#E7B65B]">
                Makespan: {fmtNum(detail.makespan_s, 2)} s
              </span>
            </div>
            <div className="space-y-2.5">
              {Object.values(timelineByNode).map((row) => (
                <div key={row.node_id} className="flex items-center gap-3">
                  <div className="w-16 font-mono-tech text-xs text-[#E7B65B] shrink-0">
                    {row.node_id}
                  </div>
                  <div className="flex-1 h-8 rounded bg-[#17131D] border border-[rgba(169,155,184,0.12)] relative overflow-hidden">
                    {row.items.map((a) => {
                      const leftPct = (a.start_time_s / maxEnd) * 100;
                      const widthPct = Math.max(2, (a.execution_time_s / maxEnd) * 100);
                      const color = a.priority >= 4 ? '#F07861' : a.deadline_met ? '#E7B65B' : '#A99BB8';
                      return (
                        <div
                          key={a.workload_id}
                          title={`${a.workload_id} (${a.workload_name})\n${a.start_time_s}s → ${a.end_time_s}s (${a.execution_time_s}s)\n${a.reason}`}
                          className="absolute top-1 bottom-1 rounded px-1.5 flex items-center text-[10px] font-mono-tech text-[#17131D] font-semibold truncate border border-[#17131D]/50"
                          style={{
                            left: `${leftPct}%`,
                            width: `${widthPct}%`,
                            backgroundColor: color,
                          }}
                        >
                          {a.workload_id}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>

            {/* Assumptions */}
            <div className="pt-3 border-t border-[rgba(169,155,184,0.12)]">
              <div className="font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8] mb-1.5">
                Simulation Assumptions
              </div>
              <ul className="grid grid-cols-1 md:grid-cols-2 gap-1.5 text-xs text-[#A99BB8]">
                {detail.assumptions.map((a, idx) => (
                  <li key={idx}>• {a}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
    </motion.div>
  );
};
