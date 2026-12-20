import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Cpu,
  Play,
  RotateCcw,
  Square,
  Zap,
  Layers,
  BrainCircuit,
  Clock,
} from 'lucide-react';
import { api, ApiError } from '../services/api';
import type {
  ComputeNode,
  MissionControlOverview,
  SchedulingStrategy,
  SimulationResult,
} from '../types/orbit';
import {
  Banner,
  LoadingPanel,
  MetricTile,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { OrbitalClusterCanvas } from '../components/topology/OrbitalClusterCanvas';
import { fmtDate, fmtNum, STRATEGY_LABELS } from '../utils/format';

export const MissionControlPage: React.FC = () => {
  const [overview, setOverview] = useState<MissionControlOverview | null>(null);
  const [lastSim, setLastSim] = useState<SimulationResult | null>(null);
  const [strategy, setStrategy] = useState<SchedulingStrategy>('least_loaded');
  const [selectedNode, setSelectedNode] = useState<ComputeNode | null>(null);
  const [loading, setLoading] = useState(true);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    try {
      setError(null);
      const data = await api.getOverview();
      setOverview(data);
      setStrategy(data.cluster.active_strategy);
      if (data.nodes.length > 0 && !selectedNode) {
        setSelectedNode(data.nodes[0]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load mission control telemetry.');
    } finally {
      setLoading(false);
    }
  }, [selectedNode]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const handleRunSimulation = async () => {
    setSimulating(true);
    setError(null);
    setNotice(null);
    try {
      const result = await api.runSimulation({
        strategy,
        persist_experiment: true,
        update_live_state: true,
        experiment_name: `Mission Run — ${STRATEGY_LABELS[strategy]}`,
      });
      setLastSim(result);
      setNotice(
        `Simulated ${result.completed_count}/${result.workload_count} workloads using ${result.strategy_label} ` +
          `(makespan ${fmtNum(result.makespan_s, 1)} s, est. ${fmtNum(result.energy.total_energy_wh, 3)} Wh).`,
      );
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Simulation failed.');
    } finally {
      setSimulating(false);
    }
  };

  const handleStopVisual = () => {
    setSimulating(false);
    setNotice('Simulation packet animation paused. Stored cluster state unchanged.');
  };

  const handleReset = async () => {
    setError(null);
    setNotice(null);
    try {
      await api.resetSimulation(false);
      setLastSim(null);
      setNotice('Cluster node utilizations and workload assignments reset to pending.');
      await loadOverview();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to reset simulation state.');
    }
  };

  if (loading) {
    return <LoadingPanel message="Initializing ORBIT Mission Control..." />;
  }

  if (!overview) {
    return (
      <div className="space-y-4">
        <SectionHeader eyebrow="Overview" title="Mission Control" />
        <Banner
          tone="error"
          title="Backend Connection Unavailable"
          message={error || 'Unable to connect to the ORBIT FastAPI backend.'}
        />
        <button
          type="button"
          onClick={() => void loadOverview()}
          className="px-4 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-medium text-sm hover:opacity-90"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  const statusTone =
    overview.cluster_status === 'nominal'
      ? 'mint'
      : overview.cluster_status === 'standby'
        ? 'amber'
        : 'danger';

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Orbital Mission Control"
        title={overview.cluster.name}
        description={overview.data_source_label}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge tone={statusTone}>Cluster {overview.cluster_status}</StatusBadge>
            <select
              aria-label="Active scheduling strategy"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value as SchedulingStrategy)}
              className="orbit-input font-mono-tech text-xs"
            >
              <option value="round_robin">Round Robin</option>
              <option value="fcfs">First Come First Served</option>
              <option value="least_loaded">Least Loaded Node</option>
              <option value="ml_intelligent" disabled={!overview.ml_model_ready}>
                ML Intelligent {!overview.ml_model_ready ? '(train first)' : ''}
              </option>
            </select>
            <button
              type="button"
              onClick={handleRunSimulation}
              disabled={simulating}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-medium text-xs uppercase tracking-wider font-mono-tech hover:bg-[#f48b76] disabled:opacity-60 transition-colors"
            >
              <Play className="w-3.5 h-3.5" />
              {simulating ? 'Simulating...' : 'Run Simulation'}
            </button>
            {simulating && (
              <button
                type="button"
                onClick={handleStopVisual}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#F07861]/40 text-[#F07861] font-mono-tech text-xs uppercase"
              >
                <Square className="w-3.5 h-3.5" />
                Stop
              </button>
            )}
            <button
              type="button"
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[rgba(169,155,184,0.25)] text-[#A99BB8] hover:text-[#E9E4EE] hover:bg-[#30263A]/60 font-mono-tech text-xs uppercase transition-colors"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Reset
            </button>
          </div>
        }
      />

      <div className="space-y-4">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        {/* Top KPI Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <MetricTile
            label="Active Compute Nodes"
            value={`${overview.active_nodes}/${overview.total_nodes}`}
            sublabel={`${fmtNum(overview.available_cpu_cores, 1)} / ${overview.total_cpu_cores} cores free`}
            accent="amber"
            icon={<Cpu className="w-4 h-4" />}
          />
          <MetricTile
            label="Workloads Queue"
            value={overview.completed_workloads}
            unit={`/ ${overview.total_workloads}`}
            sublabel={`${overview.pending_workloads} pending · ${overview.unassignable_workloads} unassignable`}
            accent={overview.pending_workloads > 0 ? 'coral' : 'mint'}
            icon={<Layers className="w-4 h-4" />}
          />
          <MetricTile
            label="Avg Execution Time"
            value={overview.avg_execution_time_s > 0 ? fmtNum(overview.avg_execution_time_s, 1) : '—'}
            unit={overview.avg_execution_time_s > 0 ? 's' : undefined}
            sublabel={
              overview.latest_makespan_s > 0
                ? `Makespan ${fmtNum(overview.latest_makespan_s, 1)} s · Imbalance ${fmtNum(overview.latest_load_imbalance, 3)}`
                : 'Run a simulation to measure'
            }
            icon={<Clock className="w-4 h-4" />}
          />
          <MetricTile
            label="Est. Energy (Simulated)"
            value={overview.total_estimated_energy_wh > 0 ? fmtNum(overview.total_estimated_energy_wh, 3) : '—'}
            unit={overview.total_estimated_energy_wh > 0 ? 'Wh' : undefined}
            sublabel={`PUE ${overview.cluster.pue_factor}× · ${overview.ml_model_ready ? `ML R² ${fmtNum(overview.ml_r2_score, 3)}` : 'ML not trained'}`}
            accent="coral"
            icon={<Zap className="w-4 h-4" />}
          />
        </div>

        {/* Center Orbital Visualization + Selected Node / Quick Actions */}
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
          <div className="xl:col-span-2">
            <OrbitalClusterCanvas
              nodes={overview.nodes}
              selectedNodeId={selectedNode?.id}
              onSelectNode={(node) => setSelectedNode(node)}
              activeStrategy={strategy}
              assignments={lastSim?.assignments || []}
              isSimulating={simulating}
            />
          </div>

          <div className="space-y-4">
            {/* Selected node telemetry inspector */}
            <div className="orbit-panel p-5">
              <div className="flex items-center justify-between mb-3">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#E7B65B]">
                  Node Inspector
                </span>
                {selectedNode && (
                  <StatusBadge tone={selectedNode.enabled ? 'mint' : 'neutral'}>
                    {selectedNode.status}
                  </StatusBadge>
                )}
              </div>
              {selectedNode ? (
                <div className="space-y-3">
                  <div>
                    <div className="font-display text-lg font-semibold text-[#E9E4EE]">
                      {selectedNode.name}
                    </div>
                    <div className="font-mono-tech text-xs text-[#A99BB8]">
                      {selectedNode.id} · {selectedNode.node_class.replace('_', ' ')} · Ring {selectedNode.orbit_ring}
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="orbit-panel-elevated p-2.5">
                      <div className="text-[#A99BB8] font-mono-tech text-[10px]">CPU</div>
                      <div className="font-mono-tech text-[#E9E4EE] mt-0.5">
                        {selectedNode.cpu_cores} cores @ {selectedNode.cpu_speed_ghz} GHz
                      </div>
                    </div>
                    <div className="orbit-panel-elevated p-2.5">
                      <div className="text-[#A99BB8] font-mono-tech text-[10px]">MEMORY</div>
                      <div className="font-mono-tech text-[#E9E4EE] mt-0.5">{selectedNode.memory_gb} GB</div>
                    </div>
                    <div className="orbit-panel-elevated p-2.5">
                      <div className="text-[#A99BB8] font-mono-tech text-[10px]">POWER ENVELOPE</div>
                      <div className="font-mono-tech text-[#E9E4EE] mt-0.5">
                        {selectedNode.idle_power_watts}–{selectedNode.max_power_watts} W
                      </div>
                    </div>
                    <div className="orbit-panel-elevated p-2.5">
                      <div className="text-[#A99BB8] font-mono-tech text-[10px]">ASSIGNED</div>
                      <div className="font-mono-tech text-[#E7B65B] mt-0.5">
                        {selectedNode.assigned_workload_count} workloads
                      </div>
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between font-mono-tech text-[10px] text-[#A99BB8] mb-1">
                      <span>CPU UTILIZATION</span>
                      <span>{fmtNum(selectedNode.current_cpu_utilization, 1)}%</span>
                    </div>
                    <div className="h-1.5 rounded-full bg-[#17131D] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[#F07861] transition-all duration-300"
                        style={{ width: `${Math.min(100, selectedNode.current_cpu_utilization)}%` }}
                      />
                    </div>
                  </div>
                  <Link
                    to="/topology"
                    className="inline-flex items-center gap-1.5 text-xs font-mono-tech text-[#E7B65B] hover:text-[#f0c77c]"
                  >
                    Manage Cluster Topology <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              ) : (
                <p className="text-xs text-[#A99BB8]">Select any orbital satellite node to inspect its specs.</p>
              )}
            </div>

            {/* Quick workflow links */}
            <div className="orbit-panel p-5 space-y-2.5">
              <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#A99BB8] mb-2">
                Research Workflows
              </div>
              <Link
                to="/scheduling"
                className="flex items-center justify-between p-2.5 rounded-lg bg-[#17131D] border border-[rgba(169,155,184,0.14)] hover:border-[#F07861]/45 transition-colors"
              >
                <span className="text-sm text-[#E9E4EE]">Compare 4 Scheduling Algorithms</span>
                <ArrowRight className="w-4 h-4 text-[#F07861]" />
              </Link>
              <Link
                to="/ml"
                className="flex items-center justify-between p-2.5 rounded-lg bg-[#17131D] border border-[rgba(169,155,184,0.14)] hover:border-[#E7B65B]/45 transition-colors"
              >
                <span className="inline-flex items-center gap-2 text-sm text-[#E9E4EE]">
                  <BrainCircuit className="w-4 h-4 text-[#E7B65B]" />
                  ML Scheduler Training
                </span>
                <span className="font-mono-tech text-[10px] text-[#E7B65B]">
                  {overview.ml_model_ready ? `R² ${fmtNum(overview.ml_r2_score, 3)}` : 'READY'}
                </span>
              </Link>
              <Link
                to="/workloads"
                className="flex items-center justify-between p-2.5 rounded-lg bg-[#17131D] border border-[rgba(169,155,184,0.14)] hover:border-[#A99BB8]/45 transition-colors"
              >
                <span className="text-sm text-[#E9E4EE]">Create or Import CSV Workloads</span>
                <ArrowRight className="w-4 h-4 text-[#A99BB8]" />
              </Link>
            </div>
          </div>
        </div>

        {/* Recent Experiment Runs */}
        <div className="orbit-panel overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[rgba(169,155,184,0.14)] flex items-center justify-between">
            <h2 className="font-display text-sm font-semibold text-[#E9E4EE]">
              Recent Experiment Runs
            </h2>
            <Link
              to="/reports"
              className="font-mono-tech text-[11px] text-[#E7B65B] hover:underline"
            >
              View All &amp; Export
            </Link>
          </div>
          {overview.recent_experiments.length === 0 ? (
            <div className="p-6 text-xs text-[#A99BB8]">
              No experiments recorded yet. Click <span className="text-[#E9E4EE]">Run Simulation</span> above to generate your first reproducible run.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8]">
                  <tr>
                    <th className="px-5 py-2.5">Experiment</th>
                    <th className="px-4 py-2.5">Strategy</th>
                    <th className="px-4 py-2.5 text-right">Makespan</th>
                    <th className="px-4 py-2.5 text-right">Avg Exec</th>
                    <th className="px-4 py-2.5 text-right">Imbalance</th>
                    <th className="px-4 py-2.5 text-right">Est. Energy</th>
                    <th className="px-5 py-2.5 text-right">Recorded</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[rgba(169,155,184,0.1)]">
                  {overview.recent_experiments.slice(0, 5).map((exp) => (
                    <tr key={exp.id} className="hover:bg-[#30263A]/35 transition-colors">
                      <td className="px-5 py-2.5 text-[#E9E4EE] font-medium">
                        {exp.name}
                        <span className="ml-2 font-mono-tech text-[10px] text-[#A99BB8]">{exp.id}</span>
                      </td>
                      <td className="px-4 py-2.5 font-mono-tech text-[#E7B65B]">
                        {STRATEGY_LABELS[exp.strategy as SchedulingStrategy] || exp.strategy}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono-tech">{fmtNum(exp.makespan_s, 2)} s</td>
                      <td className="px-4 py-2.5 text-right font-mono-tech">{fmtNum(exp.avg_execution_time_s, 2)} s</td>
                      <td className="px-4 py-2.5 text-right font-mono-tech">{fmtNum(exp.load_imbalance_index, 3)}</td>
                      <td className="px-4 py-2.5 text-right font-mono-tech text-[#F07861]">
                        {fmtNum(exp.total_energy_wh, 4)} Wh
                      </td>
                      <td className="px-5 py-2.5 text-right font-mono-tech text-[#A99BB8]">
                        {fmtDate(exp.created_at)}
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
