import { useEffect, useMemo, useState } from 'react';
import { Link, NavLink, Route, Routes, useLocation } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';
import {
  Activity, Bell, BookOpen, BrainCircuit, CalendarDays, CheckCheck, ChevronDown,
  CircleUserRound, FileSearch, LayoutDashboard, ListChecks, Menu, MessageSquareText,
  PanelLeftClose, PanelLeftOpen, Search, Settings, ShieldCheck, Sparkles, X,
} from 'lucide-react';
import DashboardPage from './pages/Dashboard';
import AssistantPage from './pages/Assistant';
import ProductivityPage from './pages/Productivity';
import RemindersPage from './pages/Reminders';
import KnowledgePage from './pages/Knowledge';
import ResearchPage from './pages/Research';
import ApprovalsPage from './pages/Approvals';
import SettingsPage from './pages/Settings';
import { api, formatDate, getOwnerId } from './lib/api';
import { ToastContext, type ToastKind } from './lib/toast';
import { ToastItem } from './components/ui';

type NotificationItem = { id: number; title: string; message: string; category: string; is_read: boolean; created_at: string };

type NavigationItem = { to: string; label: string; icon: LucideIcon; end?: boolean };
const navigation: { label: string; items: NavigationItem[] }[] = [
  { label: 'WORKSPACE', items: [
    { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
    { to: '/assistant', label: 'AI Assistant', icon: BrainCircuit },
    { to: '/productivity', label: 'Productivity', icon: ListChecks },
    { to: '/reminders', label: 'Reminders', icon: Bell },
  ]},
  { label: 'KNOWLEDGE', items: [
    { to: '/knowledge', label: 'Knowledge Base', icon: BookOpen },
    { to: '/research', label: 'Research Center', icon: FileSearch },
  ]},
  { label: 'CONTROL', items: [
    { to: '/approvals', label: 'Approvals & Activity', icon: ShieldCheck },
    { to: '/settings', label: 'Settings', icon: Settings },
  ]},
];

const routeTitles: Record<string, { title: string; hint: string }> = {
  '/': { title: 'Overview', hint: 'Your personal command center' },
  '/assistant': { title: 'AI Assistant', hint: 'Think, plan and get things done' },
  '/productivity': { title: 'Productivity', hint: 'Tasks, goals and daily progress' },
  '/reminders': { title: 'Reminders', hint: 'Never lose track of the important things' },
  '/knowledge': { title: 'Knowledge Base', hint: 'Your information, searchable by meaning' },
  '/research': { title: 'Research Center', hint: 'Evidence, sources and structured reports' },
  '/approvals': { title: 'Approvals & Activity', hint: 'Human decisions and workflow visibility' },
  '/settings': { title: 'Settings', hint: 'Preferences and workspace controls' },
};

export default function App() {
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [recentConversations, setRecentConversations] = useState<{ id: number; title: string; updated_at?: string }[]>([]);
  const [toastItems, setToastItems] = useState<{ id: number; message: string; kind: ToastKind }[]>([]);
  const [ownerId, setOwnerId] = useState(getOwnerId());
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const routeInfo = useMemo(() => routeTitles[location.pathname] || routeTitles['/'], [location.pathname]);
  const unread = notifications.filter(item => !item.is_read).length;

  function notify(message: string, kind: ToastKind = 'info') {
    const id = Date.now() + Math.random();
    setToastItems(current => [...current, { id, message, kind }]);
    window.setTimeout(() => setToastItems(current => current.filter(item => item.id !== id)), 4200);
  }

  async function loadNotifications() {
    try { const result = await api.get<any>('/api/notifications?limit=8'); setNotifications(result.notifications || []); }
    catch { /* The page content will show connection errors; keep the shell usable. */ }
  }

  useEffect(() => {
    void api.get<any>('/health', false).then(() => setApiOnline(true)).catch(() => setApiOnline(false));
    void loadNotifications();
    void api.get<any>('/api/conversations').then(result => setRecentConversations((result.conversations || []).slice(0, 4))).catch(() => setRecentConversations([]));
    const timer = window.setInterval(() => { void api.get<any>('/health', false).then(() => setApiOnline(true)).catch(() => setApiOnline(false)); }, 30000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const update = () => setOwnerId(getOwnerId());
    window.addEventListener('daykeeper-owner-changed', update);
    return () => window.removeEventListener('daykeeper-owner-changed', update);
  }, []);

  useEffect(() => { setMobileOpen(false); setNotificationsOpen(false); }, [location.pathname]);

  async function markRead(id: number) {
    try { await api.post(`/api/notifications/${id}/read`, {}); setNotifications(current => current.map(item => item.id === id ? { ...item, is_read: true } : item)); }
    catch (err) { notify(err instanceof Error ? err.message : 'Could not mark as read.', 'error'); }
  }
  async function markAllRead() {
    try { await api.post('/api/notifications/read-all', {}); setNotifications(current => current.map(item => ({ ...item, is_read: true }))); notify('Notifications marked as read.', 'success'); }
    catch (err) { notify(err instanceof Error ? err.message : 'Could not update notifications.', 'error'); }
  }

  return <ToastContext.Provider value={notify}>
    <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      {mobileOpen && <button className="mobile-scrim" aria-label="Close menu" onClick={() => setMobileOpen(false)}/>}
      <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''} ${collapsed ? 'collapsed' : ''}`}>
        <div className="brand-row"><div className="brand-mark"><Sparkles size={18}/></div>{!collapsed && <div className="brand-copy"><strong>daykeeper<span>.</span></strong><small>PERSONAL AI WORKSPACE</small></div>}<button className="sidebar-collapse" onClick={() => setCollapsed(v => !v)} title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>{collapsed ? <PanelLeftOpen size={17}/> : <PanelLeftClose size={17}/>}</button></div>
        <nav className="sidebar-nav">{navigation.map(group => <div className="nav-group" key={group.label}><div className="nav-group-label">{!collapsed ? group.label : '···'}</div>{group.items.map(item => { const Icon = item.icon; return <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`} title={collapsed ? item.label : undefined}><Icon size={18}/>{!collapsed && <span>{item.label}</span>}{item.to === '/approvals' && unread > 0 && <i className="nav-unread"/>}</NavLink>; })}</div>)}</nav>
        <div className="sidebar-bottom"><div className={`connection-pill ${apiOnline ? 'connected' : apiOnline === false ? 'disconnected' : ''}`}><span className="connection-dot"/>{!collapsed && <span>{apiOnline ? 'API connected' : apiOnline === false ? 'API offline' : 'Checking API'}</span>}</div><div className="profile-mini"><div className="profile-avatar"><CircleUserRound size={19}/></div>{!collapsed && <div><strong>Local workspace</strong><small>Owner ID · {ownerId}</small></div>}</div></div>
      </aside>
      <div className="main-shell">
        <header className="topbar"><div className="topbar-left"><button className="mobile-menu-button" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu size={21}/></button><div><div className="breadcrumbs">Mir’s Workspace <span>/</span> <strong>{routeInfo.title}</strong></div><div className="topbar-hint">{routeInfo.hint}</div></div></div><div className="topbar-right"><div className="date-chip"><CalendarDays size={15}/>{new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'short', day: 'numeric', year: 'numeric' }).format(new Date())}</div><div className="notification-wrap"><button className={`icon-button notification-trigger ${notificationsOpen ? 'selected' : ''}`} onClick={() => { setNotificationsOpen(v => !v); void loadNotifications(); }} aria-label="Notifications"><Bell size={19}/>{unread > 0 && <i className="notification-count">{unread > 9 ? '9+' : unread}</i>}</button>{notificationsOpen && <div className="notification-popover"><div className="popover-header"><div><strong>Notifications</strong><small>{unread} unread</small></div><button onClick={() => void markAllRead()}>Mark all read</button></div><div className="popover-list">{notifications.length ? notifications.slice(0,8).map(item => <button className={`popover-notification ${item.is_read ? 'read' : ''}`} key={item.id} onClick={() => !item.is_read && void markRead(item.id)}><span className={`notification-mark ${item.is_read ? '' : 'notification-mark-unread'}`}/><span><strong>{item.title}</strong><small>{item.message}</small><em>{formatDate(item.created_at)}</em></span></button>) : <p className="muted popover-empty">No notifications yet.</p>}</div><Link to="/approvals" className="popover-footer">View activity <ArrowIcon/></Link></div>}</div><Link to="/settings" className="topbar-avatar" aria-label="Settings"><CircleUserRound size={20}/></Link></div></header>
        <div className={`workspace-body ${location.pathname === '/assistant' ? 'workspace-body-assistant' : ''}`}><main className="page-container"><Routes><Route path="/" element={<DashboardPage/>}/><Route path="/assistant" element={<AssistantPage/>}/><Route path="/productivity" element={<ProductivityPage/>}/><Route path="/reminders" element={<RemindersPage/>}/><Route path="/knowledge" element={<KnowledgePage/>}/><Route path="/research" element={<ResearchPage/>}/><Route path="/approvals" element={<ApprovalsPage/>}/><Route path="/settings" element={<SettingsPage/>}/><Route path="*" element={<DashboardPage/>}/></Routes></main>{location.pathname !== '/assistant' && <ContextRail conversations={recentConversations} notifications={notifications.slice(0, 4)} apiOnline={apiOnline}/>}</div>
        <footer className="app-footer"><span>DAYKEEPER AI</span><span>Built around your services · Local workspace</span></footer>
      </div>
      <div className="toast-stack">{toastItems.map(item => <ToastItem key={item.id} {...item} onClose={() => setToastItems(current => current.filter(x => x.id !== item.id))}/>)}</div>
    </div>
  </ToastContext.Provider>;
}
function ArrowIcon() { return <span aria-hidden="true">↗</span>; }

function ContextRail({ conversations, notifications, apiOnline }: {
  conversations: { id: number; title: string; updated_at?: string }[];
  notifications: NotificationItem[];
  apiOnline: boolean | null;
}) {
  return <aside className="global-context-rail">
    <section className="rail-section">
      <div className="rail-heading">RECENT CONTEXT <span>↗</span></div>
      {conversations.length ? conversations.map((item) => <Link className="rail-context-item" key={item.id} to={`/assistant?conversation_id=${item.id}`}><span className="rail-indicator violet"/><span><strong>{item.title || `Conversation ${item.id}`}</strong><small>{item.updated_at ? formatDate(item.updated_at, { dateStyle: 'medium' }) : 'Conversation history'}</small></span></Link>) : <div className="rail-empty">Your recent conversations will appear here.</div>}
    </section>
    <section className="rail-section">
      <div className="rail-heading">ASSISTANT ACTIVITY</div>
      {notifications.length ? notifications.map((item) => <div className="rail-activity-item" key={item.id}><span className={`rail-indicator ${item.is_read ? 'muted' : 'cyan'}`}/><span><strong>{item.title}</strong><small>{item.message}</small></span></div>) : <div className="rail-empty">No new activity yet. Daykeeper will show reminders, research updates and approvals here.</div>}
    </section>
    <section className="rail-section rail-status-section">
      <div className="rail-heading">ASSISTANT STATUS</div>
      <div className="rail-status-card"><span className={`rail-status-dot ${apiOnline ? 'online' : apiOnline === false ? 'offline' : ''}`}/><strong>{apiOnline ? 'Ready when you are' : apiOnline === false ? 'Backend unavailable' : 'Checking connection'}</strong><small>{apiOnline ? 'Your workspace is connected.' : 'Start the Daykeeper API to use your services.'}</small><Link to="/assistant">Talk to Daykeeper <ArrowIcon/></Link></div>
    </section>
    <div className="rail-footer"><span className="rail-dot"/> {apiOnline ? 'CONNECTED' : 'LOCAL WORKSPACE'} <span>·</span> LangGraph</div>
  </aside>;
}
