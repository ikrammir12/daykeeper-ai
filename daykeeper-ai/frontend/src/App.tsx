import { useMemo, useState } from 'react';
import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { ToastContext, ToastKind } from './lib/toast';
import ProductivityPage from './pages/Productivity';
import './integrated-pages.css';

type ToastItem = { id: number; message: string; kind: ToastKind };

const designPages = {
  overview: { title: 'Overview', src: '/designs/overview/Overview.dc.html' },
  assistant: { title: 'Voice Assistant', src: '/designs/assistant/Main.dc.html' },
  reminders: { title: 'Reminders', src: '/designs/reminders/Reminders.dc.html' },
  knowledge: { title: 'Knowledge Base', src: '/designs/knowledge/Knowledge.dc.html' },
  research: { title: 'Research Center', src: '/designs/research/Research.dc.html' },
  approvals: { title: 'Approvals', src: '/designs/approvals/Approvals.dc.html' },
  settings: { title: 'Settings', src: '/designs/settings/Settings.dc.html' },
} as const;

function DesignFrame({ page }: { page: (typeof designPages)[keyof typeof designPages] }) {
  return (
    <iframe
      className="design-page-frame"
      title={`Daykeeper ${page.title}`}
      src={page.src}
      allow="microphone"
      referrerPolicy="same-origin"
    />
  );
}

function ProductivityWorkspace() {
  const location = useLocation();
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const notify = (message: string, kind: ToastKind = 'info') => {
    const id = Date.now() + Math.random();
    setToasts((items) => [...items, { id, message, kind }]);
    window.setTimeout(() => setToasts((items) => items.filter((item) => item.id !== id)), 4200);
  };
  const nav = [
    ['/', 'Overview'], ['/assistant', 'Voice Assistant'], ['/productivity', 'Productivity'],
    ['/reminders', 'Reminders'], ['/knowledge', 'Knowledge Base'], ['/research', 'Research Center'],
    ['/approvals', 'Approvals'], ['/settings', 'Settings'],
  ];
  const current = useMemo(() => nav.find(([path]) => path === location.pathname)?.[1] || 'Productivity', [location.pathname]);

  return (
    <ToastContext.Provider value={notify}>
      <div className="productivity-workspace">
        <header className="productivity-topbar">
          <Link className="productivity-brand" to="/">daykeeper<span>.</span></Link>
          <nav aria-label="Daykeeper pages">
            {nav.map(([path, label]) => (
              <Link key={path} to={path} className={path === '/productivity' ? 'active' : ''}>{label}</Link>
            ))}
          </nav>
          <span className="productivity-current">{current}</span>
        </header>
        <main className="productivity-content"><ProductivityPage /></main>
        <div className="productivity-toast-stack" aria-live="polite">
          {toasts.map((item) => <div key={item.id} className={`productivity-toast ${item.kind}`}>{item.message}</div>)}
        </div>
      </div>
    </ToastContext.Provider>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<DesignFrame page={designPages.overview} />} />
      <Route path="/assistant" element={<DesignFrame page={designPages.assistant} />} />
      <Route path="/reminders" element={<DesignFrame page={designPages.reminders} />} />
      <Route path="/knowledge" element={<DesignFrame page={designPages.knowledge} />} />
      <Route path="/research" element={<DesignFrame page={designPages.research} />} />
      <Route path="/approvals" element={<DesignFrame page={designPages.approvals} />} />
      <Route path="/settings" element={<DesignFrame page={designPages.settings} />} />
      <Route path="/productivity" element={<ProductivityWorkspace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
