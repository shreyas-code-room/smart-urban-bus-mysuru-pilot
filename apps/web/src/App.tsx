import React from 'react';
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './stores/authStore';
import { Navbar } from './components/Navbar';
import { HomePage } from './features/home/HomePage';
import { LiveTrackingPage } from './features/tracking/LiveTrackingPage';
import { RoutesEtaPage } from './features/routes/RoutesEtaPage';
import { TrafficDemoPage } from './features/demo/TrafficDemoPage';
import { ControlCentrePage } from './features/control/ControlCentrePage';
import { TechnologyPage } from './features/home/TechnologyPage';
import { AboutPage } from './features/home/AboutPage';
import { LoginPage } from './features/admin/LoginPage';
import { OperatorDashboardPage } from './features/admin/OperatorDashboardPage';

export const AppRoutes: React.FC = () => (
  <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
    <Navbar />
    <main className="flex-1">
      <Routes>
        <Route path="/" element={<LiveTrackingPage />} />
        <Route path="/dashboard" element={<LiveTrackingPage />} />
        <Route path="/tracking" element={<LiveTrackingPage />} />
        <Route path="/routes" element={<RoutesEtaPage />} />
        <Route path="/prediction" element={<RoutesEtaPage />} />
        <Route path="/demo" element={<TrafficDemoPage />} />
        <Route path="/traffic" element={<TrafficDemoPage />} />
        <Route path="/control-centre" element={<ControlCentrePage />} />
        <Route path="/admin" element={<OperatorDashboardPage />} />
        <Route path="/admin/*" element={<OperatorDashboardPage />} />
        <Route path="/operator" element={<OperatorDashboardPage />} />
        <Route path="/admin/login" element={<LoginPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/overview" element={<HomePage />} />
        <Route path="/technology" element={<TechnologyPage />} />
        <Route path="/about" element={<AboutPage />} />
      </Routes>
    </main>
    <footer className="bg-navy-950 text-slate-400 text-xs py-6 border-t border-navy-800 mt-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row justify-between items-center gap-3">
        <div className="font-medium text-slate-300">
          Smart Urban Bus – Mysuru Pilot • © OpenStreetMap contributors (ODbL)
        </div>
        <div className="flex items-center gap-4">
          <Link to="/overview" className="hover:text-teal-400 transition-colors">
            Project Overview
          </Link>
          <Link to="/technology" className="hover:text-teal-400 transition-colors">
            ITS &amp; EV Concept
          </Link>
          <Link to="/about" className="hover:text-teal-400 transition-colors">
            Data Provenance
          </Link>
        </div>
      </div>
    </footer>
  </div>
);

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
