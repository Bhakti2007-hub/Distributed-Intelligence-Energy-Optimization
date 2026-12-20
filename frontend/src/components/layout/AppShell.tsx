import React, { useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  BrainCircuit,
  FileText,
  Gauge,
  Layers,
  Menu,
  Orbit,
  SlidersHorizontal,
  X,
  Zap,
} from 'lucide-react';
import { SimulationNotice } from '../common/Primitives';

const NAV_ITEMS = [
  { to: '/', label: 'Mission Control', icon: Gauge, end: true },
  { to: '/topology', label: 'Cluster Topology', icon: Orbit },
  { to: '/workloads', label: 'Workload Studio', icon: Layers },
  { to: '/scheduling', label: 'Scheduling Lab', icon: SlidersHorizontal },
  { to: '/ml', label: 'ML Engine', icon: BrainCircuit },
  { to: '/energy', label: 'Energy Intelligence', icon: Zap },
  { to: '/observatory', label: 'Observatory', icon: BarChart3 },
  { to: '/reports', label: 'Experiment Reports', icon: FileText },
];

export const AppShell: React.FC = () => {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navContent = (
    <div className="flex flex-col h-full">
      <div className="px-5 py-5 border-b border-[rgba(169,155,184,0.14)] flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full border border-[#F07861]/70 bg-[#30263A] flex items-center justify-center relative">
            <div className="w-2.5 h-2.5 rounded-full bg-[#F07861]" />
            <div className="w-1.5 h-1.5 rounded-full bg-[#E7B65B] absolute -top-0.5 right-0.5" />
          </div>
          <div>
            <div className="font-display font-bold tracking-[0.16em] text-sm text-[#E9E4EE]">
              ORBIT
            </div>
            <div className="font-mono-tech text-[9px] uppercase tracking-[0.18em] text-[#A99BB8]">
              Instrumentation v1.0
            </div>
          </div>
        </div>
        <button
          type="button"
          className="lg:hidden text-[#A99BB8] hover:text-[#E9E4EE]"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Main navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors ${
                isActive
                  ? 'bg-[#30263A] text-[#E9E4EE] border border-[#F07861]/35 font-medium'
                  : 'text-[#A99BB8] hover:text-[#E9E4EE] hover:bg-[#30263A]/45 border border-transparent'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon className={`w-4 h-4 shrink-0 ${isActive ? 'text-[#F07861]' : 'text-[#A99BB8]'}`} />
                <span>{label}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="p-4 border-t border-[rgba(169,155,184,0.14)]">
        <div className="rounded-lg bg-[#17131D] border border-[rgba(169,155,184,0.14)] p-3">
          <div className="flex items-center gap-2 text-[11px] font-mono-tech text-[#E7B65B] mb-1">
            <Activity className="w-3.5 h-3.5" />
            SIMULATION ENVIRONMENT
          </div>
          <p className="text-[11px] text-[#A99BB8] leading-relaxed">
            Deterministic compute simulator with Scikit-learn scheduling &amp; transparent energy estimates.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#17131D] instrument-grid text-[#E9E4EE]">
      {/* Desktop sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:shrink-0 lg:flex-col bg-[#211A29] border-r border-[rgba(169,155,184,0.14)] sticky top-0 h-screen">
        {navContent}
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/65"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[80vw] bg-[#211A29] border-r border-[rgba(169,155,184,0.2)] h-full">
            {navContent}
          </aside>
        </div>
      )}

      {/* Main viewport */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-[rgba(169,155,184,0.14)] bg-[#17131D]/90 backdrop-blur-sm sticky top-0 z-30 px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="lg:hidden text-[#A99BB8] hover:text-[#E9E4EE]"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="font-mono-tech text-[11px] uppercase tracking-[0.16em] text-[#A99BB8] hidden sm:inline">
              Distributed Intelligence &amp; Energy Optimization
            </span>
          </div>
          <div className="flex items-center gap-3">
            <SimulationNotice />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
