import React, { useCallback, useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Plus, Power, Save, Trash2 } from 'lucide-react';
import { api, ApiError } from '../services/api';
import type { ComputeNode, NodeClass, SchedulingStrategy, Workload } from '../types/orbit';
import {
  Banner,
  LoadingPanel,
  SectionHeader,
  StatusBadge,
} from '../components/common/Primitives';
import { OrbitalClusterCanvas } from '../components/topology/OrbitalClusterCanvas';
import { fmtNum, NODE_CLASS_LABELS } from '../utils/format';

export const TopologyPage: React.FC = () => {
  const [nodes, setNodes] = useState<ComputeNode[]>([]);
  const [workloads, setWorkloads] = useState<Workload[]>([]);
  const [activeStrategy, setActiveStrategy] = useState<SchedulingStrategy>('least_loaded');
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showAddForm, setShowAddForm] = useState(false);

  const [newNode, setNewNode] = useState({
    name: 'Apollo-Node',
    node_class: 'balanced' as NodeClass,
    cpu_cores: 8,
    cpu_speed_ghz: 3.3,
    memory_gb: 64,
    idle_power_watts: 60,
    max_power_watts: 215,
    network_bandwidth_gbps: 15,
    orbit_ring: 2,
    orbit_angle_deg: 150,
  });

  const [editDraft, setEditDraft] = useState<{
    cpu_cores: number;
    memory_gb: number;
    idle_power_watts: number;
    max_power_watts: number;
  } | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [nodeData, wlData, cfg] = await Promise.all([
        api.listNodes(),
        api.listWorkloads(),
        api.getClusterConfig(),
      ]);
      setNodes(nodeData);
      setWorkloads(wlData);
      setActiveStrategy(cfg.active_strategy);
      if (nodeData.length > 0 && !selectedNodeId) {
        setSelectedNodeId(nodeData[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load cluster topology.');
    } finally {
      setLoading(false);
    }
  }, [selectedNodeId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const selectedNode = nodes.find((n) => n.id === selectedNodeId) || null;

  useEffect(() => {
    if (selectedNode) {
      setEditDraft({
        cpu_cores: selectedNode.cpu_cores,
        memory_gb: selectedNode.memory_gb,
        idle_power_watts: selectedNode.idle_power_watts,
        max_power_watts: selectedNode.max_power_watts,
      });
    } else {
      setEditDraft(null);
    }
  }, [selectedNode]);

  const handleAddNode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (newNode.max_power_watts < newNode.idle_power_watts) {
      setError('Max power must be greater than or equal to idle power.');
      return;
    }
    try {
      const created = await api.createNode(newNode);
      setShowAddForm(false);
      setSelectedNodeId(created.id);
      setNotice(`Added node ${created.id} (${created.name}) to orbital ring ${created.orbit_ring}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to create node.');
    }
  };

  const handleToggleEnabled = async (node: ComputeNode) => {
    setError(null);
    try {
      const updated = await api.updateNode(node.id, { enabled: !node.enabled });
      setNotice(`${updated.id} ${updated.enabled ? 'enabled' : 'disabled'}. Workloads detached if disabled.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to toggle node state.');
    }
  };

  const handleSaveCapacity = async () => {
    if (!selectedNode || !editDraft) return;
    setError(null);
    if (editDraft.max_power_watts < editDraft.idle_power_watts) {
      setError('Max power must be greater than or equal to idle power.');
      return;
    }
    try {
      await api.updateNode(selectedNode.id, editDraft);
      setNotice(`Updated capacity and power envelope for ${selectedNode.id}.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to update node capacity.');
    }
  };

  const handleDeleteNode = async (node: ComputeNode) => {
    setError(null);
    try {
      await api.deleteNode(node.id);
      if (selectedNodeId === node.id) setSelectedNodeId(null);
      setNotice(`Removed node ${node.id} from the simulated cluster.`);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to remove node.');
    }
  };

  if (loading) return <LoadingPanel message="Mapping orbital cluster nodes..." />;

  const nodeAssignments = selectedNode
    ? workloads.filter((w) => w.assigned_node_id === selectedNode.id)
    : [];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Cluster Topology Explorer"
        title="Orbital Compute Constellation"
        description="Inspect node telemetry, modify capacities, toggle availability, and add or remove simulated compute nodes."
        actions={
          <button
            type="button"
            onClick={() => setShowAddForm((prev) => !prev)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-[#F07861] text-[#17131D] font-mono-tech text-xs font-medium uppercase tracking-wider hover:bg-[#f48b76]"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Node
          </button>
        }
      />

      <div className="space-y-4">
        {error && <Banner tone="error" message={error} onDismiss={() => setError(null)} />}
        {notice && <Banner tone="success" message={notice} onDismiss={() => setNotice(null)} />}

        {showAddForm && (
          <form onSubmit={handleAddNode} className="orbit-panel p-5 space-y-4">
            <div className="font-display text-sm font-semibold text-[#E9E4EE]">
              Provision Simulated Compute Node
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Name
                <input
                  className="orbit-input"
                  value={newNode.name}
                  required
                  minLength={2}
                  onChange={(e) => setNewNode({ ...newNode, name: e.target.value })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Class
                <select
                  className="orbit-input"
                  value={newNode.node_class}
                  onChange={(e) => setNewNode({ ...newNode, node_class: e.target.value as NodeClass })}
                >
                  <option value="compute_optimized">Compute Optimized</option>
                  <option value="memory_optimized">Memory Optimized</option>
                  <option value="balanced">Balanced</option>
                  <option value="eco_efficiency">Eco Efficiency</option>
                </select>
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                CPU Cores
                <input
                  type="number"
                  min={1}
                  max={256}
                  className="orbit-input font-mono-tech"
                  value={newNode.cpu_cores}
                  onChange={(e) => setNewNode({ ...newNode, cpu_cores: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Memory (GB)
                <input
                  type="number"
                  min={1}
                  max={2048}
                  className="orbit-input font-mono-tech"
                  value={newNode.memory_gb}
                  onChange={(e) => setNewNode({ ...newNode, memory_gb: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Orbit Ring (1–3)
                <input
                  type="number"
                  min={1}
                  max={3}
                  className="orbit-input font-mono-tech"
                  value={newNode.orbit_ring}
                  onChange={(e) => setNewNode({ ...newNode, orbit_ring: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Clock (GHz)
                <input
                  type="number"
                  step="0.1"
                  min={0.8}
                  max={6}
                  className="orbit-input font-mono-tech"
                  value={newNode.cpu_speed_ghz}
                  onChange={(e) => setNewNode({ ...newNode, cpu_speed_ghz: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Idle Power (W)
                <input
                  type="number"
                  min={5}
                  max={1000}
                  className="orbit-input font-mono-tech"
                  value={newNode.idle_power_watts}
                  onChange={(e) => setNewNode({ ...newNode, idle_power_watts: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Max Power (W)
                <input
                  type="number"
                  min={15}
                  max={3000}
                  className="orbit-input font-mono-tech"
                  value={newNode.max_power_watts}
                  onChange={(e) => setNewNode({ ...newNode, max_power_watts: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Link BW (Gbps)
                <input
                  type="number"
                  min={1}
                  max={400}
                  className="orbit-input font-mono-tech"
                  value={newNode.network_bandwidth_gbps}
                  onChange={(e) => setNewNode({ ...newNode, network_bandwidth_gbps: Number(e.target.value) })}
                />
              </label>
              <label className="text-xs text-[#A99BB8] flex flex-col gap-1">
                Angle (deg)
                <input
                  type="number"
                  min={0}
                  max={360}
                  className="orbit-input font-mono-tech"
                  value={newNode.orbit_angle_deg}
                  onChange={(e) => setNewNode({ ...newNode, orbit_angle_deg: Number(e.target.value) })}
                />
              </label>
            </div>
            <div className="flex items-center gap-2 justify-end">
              <button
                type="button"
                onClick={() => setShowAddForm(false)}
                className="px-3 py-1.5 rounded-lg text-xs text-[#A99BB8] hover:text-[#E9E4EE]"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-1.5 rounded-lg bg-[#E7B65B] text-[#17131D] font-mono-tech text-xs font-medium uppercase"
              >
                Create Node
              </button>
            </div>
          </form>
        )}

        <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
          <div className="xl:col-span-2">
            <OrbitalClusterCanvas
              nodes={nodes}
              selectedNodeId={selectedNodeId}
              onSelectNode={(n) => setSelectedNodeId(n.id)}
              activeStrategy={activeStrategy}
            />
          </div>

          <div className="orbit-panel p-5 space-y-4">
            <div className="flex items-center justify-between">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#E7B65B]">
                Satellite Inspector
              </span>
              {selectedNode && (
                <StatusBadge tone={selectedNode.enabled ? 'mint' : 'danger'}>
                  {selectedNode.enabled ? selectedNode.status : 'disabled'}
                </StatusBadge>
              )}
            </div>
            {selectedNode && editDraft ? (
              <>
                <div>
                  <h2 className="font-display text-xl font-semibold text-[#E9E4EE]">{selectedNode.name}</h2>
                  <p className="font-mono-tech text-xs text-[#A99BB8]">
                    {selectedNode.id} · {NODE_CLASS_LABELS[selectedNode.node_class]} Class
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <label className="text-[11px] font-mono-tech text-[#A99BB8] flex flex-col gap-1">
                    CPU CORES
                    <input
                      type="number"
                      min={1}
                      max={256}
                      className="orbit-input font-mono-tech"
                      value={editDraft.cpu_cores}
                      onChange={(e) => setEditDraft({ ...editDraft, cpu_cores: Number(e.target.value) })}
                    />
                  </label>
                  <label className="text-[11px] font-mono-tech text-[#A99BB8] flex flex-col gap-1">
                    MEMORY (GB)
                    <input
                      type="number"
                      min={1}
                      max={2048}
                      className="orbit-input font-mono-tech"
                      value={editDraft.memory_gb}
                      onChange={(e) => setEditDraft({ ...editDraft, memory_gb: Number(e.target.value) })}
                    />
                  </label>
                  <label className="text-[11px] font-mono-tech text-[#A99BB8] flex flex-col gap-1">
                    IDLE (W)
                    <input
                      type="number"
                      min={5}
                      max={1000}
                      className="orbit-input font-mono-tech"
                      value={editDraft.idle_power_watts}
                      onChange={(e) => setEditDraft({ ...editDraft, idle_power_watts: Number(e.target.value) })}
                    />
                  </label>
                  <label className="text-[11px] font-mono-tech text-[#A99BB8] flex flex-col gap-1">
                    MAX (W)
                    <input
                      type="number"
                      min={15}
                      max={3000}
                      className="orbit-input font-mono-tech"
                      value={editDraft.max_power_watts}
                      onChange={(e) => setEditDraft({ ...editDraft, max_power_watts: Number(e.target.value) })}
                    />
                  </label>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={handleSaveCapacity}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#E7B65B] text-[#17131D] font-mono-tech text-xs font-medium"
                  >
                    <Save className="w-3.5 h-3.5" />
                    Save Changes
                  </button>
                  <button
                    type="button"
                    onClick={() => handleToggleEnabled(selectedNode)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[rgba(169,155,184,0.28)] text-[#E9E4EE] hover:bg-[#30263A] font-mono-tech text-xs"
                  >
                    <Power className="w-3.5 h-3.5" />
                    {selectedNode.enabled ? 'Disable' : 'Enable'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteNode(selectedNode)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#F07861]/35 text-[#F07861] hover:bg-[#F07861]/12 font-mono-tech text-xs"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Remove
                  </button>
                </div>

                <div className="pt-3 border-t border-[rgba(169,155,184,0.14)]">
                  <div className="font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8] mb-2">
                    Assigned Workloads ({nodeAssignments.length})
                  </div>
                  {nodeAssignments.length === 0 ? (
                    <p className="text-xs text-[#A99BB8]/80">No workloads currently assigned to {selectedNode.id}.</p>
                  ) : (
                    <ul className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                      {nodeAssignments.map((w) => (
                        <li
                          key={w.id}
                          className="p-2 rounded bg-[#17131D] border border-[rgba(169,155,184,0.12)] flex items-center justify-between text-xs"
                        >
                          <span className="truncate pr-2 text-[#E9E4EE]">{w.name}</span>
                          <span className="font-mono-tech text-[10px] text-[#E7B65B] shrink-0">
                            {w.cpu_demand_cores}c / {w.memory_gb}G
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            ) : (
              <p className="text-xs text-[#A99BB8]">Click a node in the orbital diagram or table below.</p>
            )}
          </div>
        </div>

        {/* Full Node Inventory Table */}
        <div className="orbit-panel overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#17131D]/60 font-mono-tech text-[10px] uppercase tracking-wider text-[#A99BB8]">
                <tr>
                  <th className="px-4 py-3">Node ID</th>
                  <th className="px-4 py-3">Name &amp; Class</th>
                  <th className="px-4 py-3 text-right">CPU</th>
                  <th className="px-4 py-3 text-right">Memory</th>
                  <th className="px-4 py-3 text-right">CPU Util</th>
                  <th className="px-4 py-3 text-right">Mem Util</th>
                  <th className="px-4 py-3 text-right">Jobs</th>
                  <th className="px-4 py-3 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[rgba(169,155,184,0.1)]">
                {nodes.map((node) => (
                  <tr
                    key={node.id}
                    onClick={() => setSelectedNodeId(node.id)}
                    className={`cursor-pointer transition-colors ${
                      selectedNodeId === node.id ? 'bg-[#30263A]/65' : 'hover:bg-[#30263A]/30'
                    }`}
                  >
                    <td className="px-4 py-2.5 font-mono-tech text-[#E7B65B]">{node.id}</td>
                    <td className="px-4 py-2.5">
                      <span className="text-[#E9E4EE] font-medium">{node.name}</span>
                      <span className="ml-2 text-[#A99BB8] font-mono-tech text-[10px]">
                        {NODE_CLASS_LABELS[node.node_class]}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono-tech">
                      {node.cpu_cores}c · {node.cpu_speed_ghz} GHz
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono-tech">{node.memory_gb} GB</td>
                    <td className="px-4 py-2.5 text-right font-mono-tech">{fmtNum(node.current_cpu_utilization, 1)}%</td>
                    <td className="px-4 py-2.5 text-right font-mono-tech">{fmtNum(node.current_memory_utilization, 1)}%</td>
                    <td className="px-4 py-2.5 text-right font-mono-tech">{node.assigned_workload_count}</td>
                    <td className="px-4 py-2.5 text-right">
                      <StatusBadge tone={node.enabled ? (node.status === 'active' ? 'coral' : 'mint') : 'neutral'}>
                        {node.enabled ? node.status : 'disabled'}
                      </StatusBadge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </motion.div>
  );
};
