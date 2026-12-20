import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Zap } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, ApiError } from '../services/api';
import type { EnergyOverviewResponse } from '../types/orbit';
import {
  Banner,
  LoadingPanel,
  MetricTile,
  SectionHeader,
} from '../components/common/Primitives';
import { fmtNum } from '../utils/format';

export const EnergyPage: React.FC = () => {
  const [data, setData] = useState<EnergyOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const res = await api.getEnergySummary();
        setData(res);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Failed to load energy overview.');
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) return <LoadingPanel message="Loading energy estimation model..." />;
  if (error || !data) {
    return (
      <div className="space-y-4">
        <SectionHeader eyebrow="Energy Intelligence" title="Energy Estimation Model" />
        <Banner tone="error" message={error || 'Unable to load energy data.'} />
      </div>
    );
  }

  const latest = data.latest_experiment_energy;
  const nodeEnergyChart = data.latest_experiment_nodes.filter((n) => n.enabled).map((n) => ({
    node: n.node_id,
    Active: n.active_energy_wh,
    Idle: n.idle_energy_wh,
  }));

  const powerProfileChart = data.node_power_profiles.map((n) => ({
    node: n.node_id,
    Idle: n.idle_power_watts,
    DynamicSpan: n.dynamic_span_watts,
    watts_per_core: n.watts_per_core,
  }));

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
      <SectionHeader
        eyebrow="Energy Intelligence"
        title="Transparent Power & Energy Estimation"
        description={data.methodology}
      />

      <div className="space-y-5">
        <Banner tone="warning" title="Simulated Estimate — Not Physical Metering" message={data.disclaimer} />

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <MetricTile
            label="Latest Est. Total Energy"
            value={latest ? fmtNum(latest.total_energy_wh, 4) : '—'}
            unit={latest ? 'Wh' : undefined}
            sublabel={latest ? `IT ${fmtNum(latest.it_energy_wh, 4)} + PUE ${fmtNum(latest.pue_overhead_wh, 4)} Wh` : 'Run a simulation'}
            accent="coral"
            icon={<Zap className="w-4 h-4" />}
          />
          <MetricTile
            label="Energy / Workload"
            value={latest ? fmtNum(latest.energy_per_workload_wh, 4) : '—'}
            unit={latest ? 'Wh' : undefined}
            sublabel={latest ? `CO₂e est. ${fmtNum(latest.estimated_co2_g, 3)} g` : 'No run recorded'}
            accent="amber"
          />
          <MetricTile
            label="Combined Power Envelope"
            value={`${Math.round(data.cluster_parameters.combined_idle_power_watts)}–${Math.round(data.cluster_parameters.combined_max_power_watts)}`}
            unit="W"
            sublabel={`${data.cluster_parameters.enabled_nodes} enabled nodes`}
          />
          <MetricTile
            label="Facility Assumptions"
            value={`${data.cluster_parameters.pue_factor}×`}
            unit="PUE"
            sublabel={`Grid ${data.cluster_parameters.grid_carbon_g_per_kwh} gCO₂e/kWh`}
            accent="mint"
          />
        </div>

        {/* Equations Panel */}
        <div className="orbit-panel p-5">
          <h2 className="font-display text-sm font-semibold text-[#E9E4EE] mb-3">
            Analytical Estimation Equations
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {data.equations.map((eq, idx) => (
              <div
                key={idx}
                className="font-mono-tech text-xs bg-[#17131D] border border-[rgba(169,155,184,0.14)] rounded-lg px-3.5 py-2.5 text-[#E7B65B]"
              >
                {eq}
              </div>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="orbit-panel p-5">
            <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
              Node Power Envelope (Idle + Dynamic Span, Watts)
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={powerProfileChart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                  <XAxis dataKey="node" stroke="#A99BB8" fontSize={11} />
                  <YAxis stroke="#A99BB8" fontSize={11} unit="W" />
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
                  <Bar dataKey="Idle" stackId="a" fill="#807094" />
                  <Bar dataKey="DynamicSpan" name="Dynamic Span" stackId="a" fill="#E7B65B" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="orbit-panel p-5">
            <h3 className="font-display text-sm font-semibold text-[#E9E4EE] mb-4">
              Latest Run: Active vs Idle Energy per Node (Wh)
            </h3>
            {nodeEnergyChart.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-xs text-[#A99BB8]">
                Run a simulation from Mission Control or Scheduling Lab to populate per-node energy breakdown.
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={nodeEnergyChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(169,155,184,0.12)" />
                    <XAxis dataKey="node" stroke="#A99BB8" fontSize={11} />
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
                    <Bar dataKey="Idle" stackId="e" fill="#A99BB8" />
                    <Bar dataKey="Active" stackId="e" fill="#F07861" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      </div>
    </motion.div>
  );
};
