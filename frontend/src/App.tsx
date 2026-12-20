import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { MissionControlPage } from './pages/MissionControlPage';
import { TopologyPage } from './pages/TopologyPage';
import { WorkloadsPage } from './pages/WorkloadsPage';
import { SchedulingLabPage } from './pages/SchedulingLabPage';
import { MLEnginePage } from './pages/MLEnginePage';
import { EnergyPage } from './pages/EnergyPage';
import { ObservatoryPage } from './pages/ObservatoryPage';
import { ReportsPage } from './pages/ReportsPage';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppShell />}>
          <Route index element={<MissionControlPage />} />
          <Route path="topology" element={<TopologyPage />} />
          <Route path="workloads" element={<WorkloadsPage />} />
          <Route path="scheduling" element={<SchedulingLabPage />} />
          <Route path="ml" element={<MLEnginePage />} />
          <Route path="energy" element={<EnergyPage />} />
          <Route path="observatory" element={<ObservatoryPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
