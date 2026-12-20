import React, { useMemo } from 'react';
import type { Assignment, ComputeNode, SchedulingStrategy } from '../../types/orbit';
import { NODE_CLASS_COLORS, STRATEGY_LABELS } from '../../utils/format';

interface OrbitalClusterCanvasProps {
  nodes: ComputeNode[];
  selectedNodeId?: string | null;
  onSelectNode?: (node: ComputeNode) => void;
  activeStrategy: SchedulingStrategy;
  assignments?: Assignment[];
  isSimulating?: boolean;
  compact?: boolean;
}

const CX = 360;
const CY = 260;
const RING_RADII: Record<number, number> = {
  1: 105,
  2: 162,
  3: 215,
};

function degToRad(deg: number): number {
  return ((deg - 90) * Math.PI) / 180;
}

function buildCurvedPath(x1: number, y1: number, x2: number, y2: number, curvature = 0.24): string {
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  const dx = x2 - x1;
  const dy = y2 - y1;
  // Perpendicular normal control point for sleek Keplerian arc
  const cx = mx - dy * curvature;
  const cy = my + dx * curvature;
  return `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
}

export const OrbitalClusterCanvas: React.FC<OrbitalClusterCanvasProps> = ({
  nodes,
  selectedNodeId,
  onSelectNode,
  activeStrategy,
  assignments = [],
  isSimulating = false,
  compact = false,
}) => {
  // Position nodes cleanly along concentric orbital rings
  const positionedNodes = useMemo(() => {
    const byRing: Record<number, ComputeNode[]> = { 1: [], 2: [], 3: [] };
    nodes.forEach((n) => {
      const ring = Math.min(3, Math.max(1, n.orbit_ring || 1));
      byRing[ring].push(n);
    });

    const result: { node: ComputeNode; x: number; y: number; path: string; angleDeg: number }[] = [];
    Object.entries(byRing).forEach(([ringKey, ringNodes]) => {
      const ring = Number(ringKey);
      const r = RING_RADII[ring];
      ringNodes.forEach((node, idx) => {
        const angleDeg =
          ringNodes.length > 0 && (node.orbit_angle_deg === 0 && idx > 0)
            ? (360 / ringNodes.length) * idx
            : node.orbit_angle_deg || (360 / Math.max(ringNodes.length, 1)) * idx;
        const rad = degToRad(angleDeg);
        const x = CX + r * Math.cos(rad);
        const y = CY + r * Math.sin(rad);
        const curvature = ring === 1 ? 0.28 : ring === 2 ? -0.22 : 0.18;
        const path = buildCurvedPath(CX, CY, x, y, curvature);
        result.push({ node, x, y, path, angleDeg });
      });
    });
    return result;
  }, [nodes]);

  const assignmentCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    assignments.forEach((a) => {
      if (a.node_id) {
        counts[a.node_id] = (counts[a.node_id] || 0) + 1;
      }
    });
    return counts;
  }, [assignments]);

  const activePackets = useMemo(() => {
    if (assignments.length === 0) {
      return positionedNodes
        .filter((p) => p.node.enabled && p.node.assigned_workload_count > 0)
        .slice(0, 6)
        .map((p, i) => ({
          key: `live-${p.node.id}`,
          path: p.path,
          color: '#E7B65B',
          duration: 2.8 + (i % 3) * 0.65,
          delay: i * 0.45,
        }));
    }
    return assignments
      .filter((a) => a.node_id)
      .slice(0, 14)
      .map((a, i) => {
        const target = positionedNodes.find((p) => p.node.id === a.node_id);
        if (!target) return null;
        return {
          key: `pkt-${a.workload_id}-${i}`,
          path: target.path,
          color: a.priority >= 4 ? '#F07861' : '#E7B65B',
          duration: Math.max(1.6, 2.8 - a.priority * 0.18) + (isSimulating ? -0.5 : 0),
          delay: (i * 0.28) % 2.4,
        };
      })
      .filter(Boolean) as { key: string; path: string; color: string; duration: number; delay: number }[];
  }, [assignments, positionedNodes, isSimulating]);

  const enabledCount = nodes.filter((n) => n.enabled).length;

  return (
    <div className="relative w-full overflow-hidden rounded-xl bg-[#17131D] border border-[rgba(169,155,184,0.16)]">
      {/* Subtle instrument corner reticles & header readout */}
      <div className="absolute top-3 left-4 z-10 flex items-center gap-2 pointer-events-none">
        <span
          className={`w-2 h-2 rounded-full ${
            isSimulating ? 'bg-[#F07861] animate-ping' : enabledCount > 0 ? 'bg-[#E7B65B]' : 'bg-[#A99BB8]/50'
          }`}
        />
        <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[#A99BB8]">
          Orbital Topology · {enabledCount}/{nodes.length} Online
        </span>
      </div>
      <div className="absolute top-3 right-4 z-10 font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[#E7B65B] pointer-events-none">
        {STRATEGY_LABELS[activeStrategy]}
      </div>

      <svg
        viewBox="0 0 720 520"
        className={`w-full block ${compact ? 'h-[340px]' : 'h-[470px]'}`}
        role="img"
        aria-label="ORBIT interactive orbital cluster topology"
      >
        <defs>
          <radialGradient id="orbitCoreGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#F07861" stopOpacity="0.24" />
            <stop offset="55%" stopColor="#30263A" stopOpacity="0.16" />
            <stop offset="100%" stopColor="#17131D" stopOpacity="0" />
          </radialGradient>
          <filter id="packetGlow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Crosshair coordinate axes */}
        <line x1="60" y1={CY} x2="660" y2={CY} stroke="#A99BB8" strokeOpacity="0.08" strokeDasharray="3 6" />
        <line x1={CX} y1="26" x2={CX} y2="494" stroke="#A99BB8" strokeOpacity="0.08" strokeDasharray="3 6" />

        {/* Ambient core field */}
        <circle cx={CX} cy={CY} r="150" fill="url(#orbitCoreGlow)" />

        {/* Concentric orbital rings with subtle tick marks */}
        {[1, 2, 3].map((ring) => {
          const r = RING_RADII[ring];
          return (
            <g key={ring}>
              <circle
                cx={CX}
                cy={CY}
                r={r}
                fill="none"
                stroke="#A99BB8"
                strokeOpacity={ring === 1 ? 0.24 : ring === 2 ? 0.17 : 0.12}
                strokeDasharray={ring === 2 ? '5 7' : undefined}
                strokeWidth="1"
              />
              <text
                x={CX + r + 5}
                y={CY - 5}
                fill="#A99BB8"
                fillOpacity="0.42"
                fontSize="8.5"
                fontFamily="IBM Plex Mono, monospace"
              >
                R{ring}
              </text>
            </g>
          );
        })}

        {/* Rotating subtle orbital vernier ring */}
        <g className="animate-orbit-slow">
          <circle
            cx={CX}
            cy={CY}
            r="240"
            fill="none"
            stroke="#E7B65B"
            strokeOpacity="0.09"
            strokeWidth="1"
            strokeDasharray="2 18"
          />
        </g>

        {/* Curved Keplerian trajectories from core to each node */}
        {positionedNodes.map(({ node, path }) => {
          const isSelected = selectedNodeId === node.id;
          const color = node.enabled ? NODE_CLASS_COLORS[node.node_class] || '#A99BB8' : '#524760';
          return (
            <path
              key={`traj-${node.id}`}
              d={path}
              fill="none"
              stroke={isSelected ? '#F07861' : color}
              strokeOpacity={isSelected ? 0.85 : node.enabled ? 0.28 : 0.14}
              strokeWidth={isSelected ? 2 : 1.15}
              strokeDasharray={node.enabled ? undefined : '4 5'}
            />
          );
        })}

        {/* Animated workload packets traveling along curved trajectories */}
        {activePackets.map((pkt) => (
          <circle key={pkt.key} r="3.4" fill={pkt.color} filter="url(#packetGlow)">
            <animateMotion
              dur={`${pkt.duration}s`}
              begin={`${pkt.delay}s`}
              repeatCount="indefinite"
              path={pkt.path}
            />
          </circle>
        ))}

        {/* Central mission dispatcher core */}
        <g>
          <circle
            cx={CX}
            cy={CY}
            r="38"
            fill="#211A29"
            stroke={isSimulating ? '#F07861' : '#E7B65B'}
            strokeOpacity="0.65"
            strokeWidth="1.5"
          />
          <circle
            cx={CX}
            cy={CY}
            r="46"
            fill="none"
            stroke="#F07861"
            strokeOpacity="0.28"
            strokeDasharray="6 6"
            className="animate-pulse-subtle"
          />
          <text
            x={CX}
            y={CY - 3}
            textAnchor="middle"
            fill="#E9E4EE"
            fontSize="12"
            fontWeight="600"
            fontFamily="Space Grotesk, sans-serif"
            letterSpacing="2"
          >
            ORBIT
          </text>
          <text
            x={CX}
            y={CY + 12}
            textAnchor="middle"
            fill="#A99BB8"
            fontSize="8"
            fontFamily="IBM Plex Mono, monospace"
          >
            DISPATCH
          </text>
        </g>

        {/* Compute node satellites with utilization arc gauges */}
        {positionedNodes.map(({ node, x, y }) => {
          const isSelected = selectedNodeId === node.id;
          const accent = node.enabled ? NODE_CLASS_COLORS[node.node_class] || '#E9E4EE' : '#5C506B';
          const radius = 22;
          const circumference = 2 * Math.PI * (radius + 5);
          const utilPct = Math.min(100, Math.max(0, node.current_cpu_utilization));
          const dashOffset = circumference * (1 - utilPct / 100);
          const workloadBadge = assignmentCounts[node.id] ?? node.assigned_workload_count;

          return (
            <g
              key={node.id}
              transform={`translate(${x.toFixed(1)}, ${y.toFixed(1)})`}
              onClick={() => onSelectNode?.(node)}
              className="cursor-pointer group"
              role="button"
              tabIndex={0}
              aria-label={`Inspect node ${node.id} (${node.name})`}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onSelectNode?.(node);
                }
              }}
            >
              {/* Selection halo */}
              {isSelected && (
                <circle r={radius + 12} fill="none" stroke="#F07861" strokeWidth="1.5" strokeDasharray="3 3" />
              )}

              {/* Outer utilization gauge track */}
              <circle
                r={radius + 5}
                fill="none"
                stroke="#30263A"
                strokeWidth="3.5"
              />
              {/* Active utilization arc */}
              {node.enabled && utilPct > 0 && (
                <circle
                  r={radius + 5}
                  fill="none"
                  stroke={utilPct > 75 ? '#F07861' : '#E7B65B'}
                  strokeWidth="3.5"
                  strokeLinecap="round"
                  strokeDasharray={circumference}
                  strokeDashoffset={dashOffset}
                  transform="rotate(-90)"
                />
              )}

              {/* Node body */}
              <circle
                r={radius}
                fill={isSelected ? '#30263A' : '#211A29'}
                stroke={accent}
                strokeWidth={isSelected ? 2.2 : 1.5}
              />

              {/* Node ID */}
              <text
                y="1"
                textAnchor="middle"
                fill={node.enabled ? '#E9E4EE' : '#A99BB8'}
                fontSize="8.5"
                fontWeight="600"
                fontFamily="IBM Plex Mono, monospace"
              >
                {node.id}
              </text>
              <text
                y="11"
                textAnchor="middle"
                fill={node.enabled ? accent : '#7A6C89'}
                fontSize="7"
                fontFamily="IBM Plex Mono, monospace"
              >
                {node.enabled ? `${Math.round(utilPct)}%` : 'OFF'}
              </text>

              {/* Workload count pill */}
              {workloadBadge > 0 && node.enabled && (
                <g transform={`translate(${radius - 2}, ${-radius + 2})`}>
                  <circle r="8.5" fill="#F07861" stroke="#17131D" strokeWidth="1.5" />
                  <text
                    y="3"
                    textAnchor="middle"
                    fill="#17131D"
                    fontSize="8.5"
                    fontWeight="700"
                    fontFamily="IBM Plex Mono, monospace"
                  >
                    {workloadBadge}
                  </text>
                </g>
              )}

              {/* Caption beneath node */}
              <text
                y={radius + 19}
                textAnchor="middle"
                fill="#A99BB8"
                fontSize="8.5"
                fontFamily="DM Sans, sans-serif"
              >
                {node.cpu_cores}c · {Math.round(node.memory_gb)}G
              </text>
            </g>
          );
        })}
      </svg>

      {/* Bottom compact legend */}
      <div className="px-4 py-2.5 border-t border-[rgba(169,155,184,0.12)] flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono-tech text-[#A99BB8]">
        <div className="flex flex-wrap items-center gap-3">
          {Object.entries(NODE_CLASS_COLORS).map(([cls, color]) => (
            <span key={cls} className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
              <span className="capitalize">{cls.replace('_', ' ')}</span>
            </span>
          ))}
        </div>
        <span className="text-[10px] opacity-80">Click any satellite node to inspect</span>
      </div>
    </div>
  );
};
