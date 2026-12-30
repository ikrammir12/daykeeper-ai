import { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { ToastContext, type ToastKind } from './lib/toast';
import Overview from './pages/Overview';
import Assistant from './pages/Assistant';
import Productivity from './pages/Productivity';
import Reminders from './pages/Reminders';
import Knowledge from './pages/Knowledge';
import Research from './pages/Research';
import Approvals from './pages/Approvals';
import Settings from './pages/Settings';

export default function App() {
  const [toasts, setToasts] = useState<{ id: number; message: string; kind: ToastKind }[]>([]);
  function notify(message: string, kind: ToastKind = 'info') {
    const id = Date.now() + Math.random();
    setToasts(t => [...t, { id, message, kind }]);
    window.setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4200);
  }
  const [toast] = useState(() => notify);
  return <ToastContext.Provider value={toast}>
    <Routes>
      <Route path="/" element={<Overview />} />
      <Route path="/assistant" element={<Assistant />} />
      <Route path="/productivity" element={<Productivity />} />
      <Route path="/reminders" element={<Reminders />} />
      <Route path="/knowledge" element={<Knowledge />} />
      <Route path="/research" element={<Research />} />
      <Route path="/approvals" element={<Approvals />} />
      <Route path="/settings" element={<Settings />} />
      <Route path="*" element={<Overview />} />
    </Routes>
    <div className="toasts" role="status">{toasts.map(t => <div key={t.id} className={`toast ${t.kind}`}>{t.message}</div>)}</div>
  </ToastContext.Provider>;
}
