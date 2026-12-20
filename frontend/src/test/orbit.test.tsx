import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { OrbitalClusterCanvas } from '../components/topology/OrbitalClusterCanvas';
import { MetricTile, SimulationNotice } from '../components/common/Primitives';
import type { ComputeNode } from '../types/orbit';

const mockNodes: ComputeNode[] = [
  {
    id: 'ORB-01',
    name: 'Helios-01',
    node_class: 'compute_optimized',
    cpu_cores: 16,
    cpu_speed_ghz: 3.8,
    memory_gb: 64,
    idle_power_watts: 85,
    max_power_watts: 310,
    network_bandwidth_gbps: 25,
    orbit_ring: 1,
    orbit_angle_deg: 20,
    enabled: true,
    status: 'active',
    current_cpu_utilization: 64,
    current_memory_utilization: 45,
    assigned_workload_count: 3,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
  {
    id: 'ORB-02',
    name: 'Solis-Eco-02',
    node_class: 'eco_efficiency',
    cpu_cores: 6,
    cpu_speed_ghz: 2.8,
    memory_gb: 32,
    idle_power_watts: 38,
    max_power_watts: 125,
    network_bandwidth_gbps: 10,
    orbit_ring: 3,
    orbit_angle_deg: 180,
    enabled: false,
    status: 'disabled',
    current_cpu_utilization: 0,
    current_memory_utilization: 0,
    assigned_workload_count: 0,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  },
];

describe('ORBIT UI Components', () => {
  it('renders MetricTile with label, value, and unit', () => {
    render(<MetricTile label="Est. Energy" value="1.234" unit="Wh" accent="coral" />);
    expect(screen.getByText('Est. Energy')).toBeInTheDocument();
    expect(screen.getByText('1.234')).toBeInTheDocument();
    expect(screen.getByText('Wh')).toBeInTheDocument();
  });

  it('clearly displays simulated estimates notice', () => {
    render(<SimulationNotice />);
    expect(screen.getByText(/Simulated Estimates/i)).toBeInTheDocument();
    expect(screen.getByText(/Not Physical Hardware/i)).toBeInTheDocument();
  });

  it('renders orbital topology nodes and handles selection clicks', () => {
    const onSelect = vi.fn();
    render(
      <OrbitalClusterCanvas
        nodes={mockNodes}
        activeStrategy="ml_intelligent"
        onSelectNode={onSelect}
      />,
    );
    expect(screen.getByText('ORB-01')).toBeInTheDocument();
    expect(screen.getByText('ORB-02')).toBeInTheDocument();
    expect(screen.getByText('OFF')).toBeInTheDocument();
    expect(screen.getByText(/1\/2 Online/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Inspect node ORB-01/i }));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith(mockNodes[0]);
  });
});
