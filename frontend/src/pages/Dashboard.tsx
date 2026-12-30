import type { ReactNode } from 'react';
import { useEffect, useState } from 'react';
import { Activity, ArrowUpRight, Bell, BookOpen, CalendarClock, CheckCircle2, Clock3, FileText, ShieldCheck, Sparkles, Target, Zap } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api, formatDate } from '../lib/api';
import { Badge, EmptyState, InlineError, Loading, PageHeader, Panel } from '../components/ui';

type Task = { id: number; title: string; status: string; due_at?: string | null; priority?: string };
type Reminder = { id: number; title: string; status: string; due_at: string };
type Notification = { id: number; title: string; message: string; category: string; created_at: string; is_read: boolean };
type Approval = { id: number; title: string; status: string; action_type: string; created_at?: string };
type ScheduleItem = { id: number; task_id: number; planned_start: string; planned_end: string; status: string };
type Note = { id: number; title: string; content: string; created_at?: string };

export default function DashboardPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [health, setHealth] = useState(false);
  const [taskServiceOnline, setTaskServiceOnline] = useState(false);
  const [reminderServiceOnline, setReminderServiceOnline] = useState(false);
  const [researchServiceOnline, setResearchServiceOnline] = useState(false);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [documents, setDocuments] = useState<any[]>([]);
  const [jobs, setJobs] = useState<any[]>([]);
  const [schedule, setSchedule] = useState<ScheduleItem[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);

  async function load() {
    setLoading(true); setError('');
    const results = await Promise.allSettled([
      api.get<any>('/health', false), api.get<any>('/api/tasks'), api.get<any>('/api/reminders'),
      api.get<any>('/api/notifications?limit=6'), api.get<any>('/api/approvals?limit=10'),
      api.get<any>('/api/documents'), api.get<any>('/api/research/jobs?limit=8'),
      api.get<any>('/api/schedule'), api.get<any>('/api/notes'),
    ]);
    if (results[0].status === 'fulfilled') setHealth(results[0].value?.status === 'healthy');
    setTaskServiceOnline(results[1].status === 'fulfilled');
    if (results[1].status === 'fulfilled') setTasks(results[1].value?.tasks || []);
    setReminderServiceOnline(results[2].status === 'fulfilled');
    if (results[2].status === 'fulfilled') setReminders(results[2].value?.reminders || []);
    if (results[3].status === 'fulfilled') setNotifications(results[3].value?.notifications || []);
    if (results[4].status === 'fulfilled') setApprovals(results[4].value?.approvals || []);
    if (results[5].status === 'fulfilled') setDocuments(results[5].value?.documents || []);
    setResearchServiceOnline(results[6].status === 'fulfilled');
    if (results[6].status === 'fulfilled') setJobs(results[6].value?.jobs || []);
    if (results[7].status === 'fulfilled') setSchedule(results[7].value?.schedule || []);
    if (results[8].status === 'fulfilled') setNotes(results[8].value?.notes || []);
    const failures = results.filter((x) => x.status === 'rejected');
    if (failures.length === results.length) setError('Daykeeper API is not responding. Start the FastAPI server and refresh.');
    setLoading(false);
  }
  useEffect(() => { void load(); }, []);

  const openTasks = tasks.filter((t) => !['completed', 'cancelled'].includes(t.status)).sort((a, b) => {
    const priority = (value: string) => value === 'high' ? 0 : value === 'medium' ? 1 : 2;
    const priorityDiff = priority(a.priority || 'medium') - priority(b.priority || 'medium');
    if (priorityDiff !== 0) return priorityDiff;
    return new Date(a.due_at || '9999-12-31').getTime() - new Date(b.due_at || '9999-12-31').getTime();
  });
  const upcomingReminders = reminders.filter((r) => r.status === 'scheduled').sort((a, b) => new Date(a.due_at).getTime() - new Date(b.due_at).getTime()).slice(0, 4);
  const pendingApprovals = approvals.filter((a) => ['pending', 'edit_requested'].includes(a.status));
  const unread = notifications.filter((n) => !n.is_read).length;
  const agenda = schedule.filter(item => new Date(item.planned_end).getTime() >= Date.now()).slice().sort((a, b) => new Date(a.planned_start).getTime() - new Date(b.planned_start).getTime()).slice(0, 5);
  const recentDocuments = documents.slice(0, 3);
  const recentNotes = notes.slice(0, 3);
  const currentHour = new Date().getHours();
  const greeting = currentHour < 12 ? 'Good morning, Ikram.' : currentHour < 17 ? 'Good afternoon, Ikram.' : 'Good evening, Ikram.';

  return <>
    <PageHeader title={greeting} description="Here’s what’s happening in your workspace today." action={<button className="button button-secondary" onClick={() => void load()}><Activity size={16}/> Refresh overview</button>} />
    {error && <InlineError message={error} />}
    {loading ? <Loading /> : <>
      <div className="welcome-banner">
        <div className="welcome-copy"><div className="welcome-kicker"><Sparkles size={14}/> YOUR PERSONAL WORKSPACE</div><h2>Your personal AI workspace.</h2><p>One place for your priorities, plans, knowledge and decisions.</p><div className="welcome-links"><Link to="/assistant" className="button button-light">Talk to Daykeeper <ArrowUpRight size={15}/></Link><Link to="/productivity" className="welcome-text-link">View today's work <ArrowUpRight size={14}/></Link></div></div>
        <div className="welcome-orbit"><div className="orbit-core"><Sparkles size={34}/></div><span className="orbit-dot orbit-dot-a"/><span className="orbit-dot orbit-dot-b"/><span className="orbit-dot orbit-dot-c"/></div>
      </div>
      <div className="stats-grid">
        <StatCard label="Active tasks" value={openTasks.length} sub={`${tasks.length} total tasks`} icon={<CheckCircle2 size={19}/>} tone="violet" />
        <StatCard label="Upcoming reminders" value={upcomingReminders.length} sub={`${reminders.filter(r => r.status === 'scheduled').length} scheduled`} icon={<Bell size={19}/>} tone="blue" />
        <StatCard label="Saved items" value={documents.length + notes.length} sub={`${documents.length} documents · ${notes.length} notes`} icon={<BookOpen size={19}/>} tone="green" />
        <StatCard label="Needs your review" value={pendingApprovals.length} sub={`${unread} unread notifications`} icon={<ShieldCheck size={19}/>} tone="amber" />
      </div>
      <div className="dashboard-columns">
        <Panel title="Today’s priorities" subtitle="A focused view of the work in progress" action={<Link to="/productivity" className="text-link">Manage tasks <ArrowUpRight size={14}/></Link>}>
          {openTasks.length ? <div className="stack-list">{openTasks.slice(0, 5).map((task) => <div className="list-row" key={task.id}><div className="task-check-empty"/><div className="list-main"><strong>{task.title}</strong><span>{task.due_at ? `Due ${formatDate(task.due_at)}` : 'No deadline'} · {task.priority || 'medium'} priority</span></div><Badge tone={task.priority === 'high' ? 'red' : 'neutral'}>{task.status}</Badge></div>)}</div> : <EmptyState icon={<Target size={22}/>} title="A clean slate" description="Your open tasks will show up here when you add them." />}
        </Panel>
        <Panel title="Upcoming schedule" subtitle="Calendar entries saved in your workspace" action={<Link to="/productivity" className="text-link">Open calendar <ArrowUpRight size={14}/></Link>}>
          {agenda.length ? <div className="agenda-list">{agenda.map(item => { const task = tasks.find(t => t.id === item.task_id); return <div className="agenda-row" key={item.id}><div className="agenda-time">{formatDate(item.planned_start, { hour: 'numeric', minute: '2-digit' })}</div><div className="agenda-marker"/><div className="agenda-copy"><strong>{task?.title || `Task #${item.task_id}`}</strong><small>{formatDate(item.planned_start, { hour: 'numeric', minute: '2-digit' })} – {formatDate(item.planned_end, { hour: 'numeric', minute: '2-digit' })}</small></div><Badge>{item.status}</Badge></div>; })}</div> : <EmptyState icon={<CalendarClock size={22}/>} title="No scheduled blocks" description="Schedule tasks in Productivity to see your day take shape." />}
        </Panel>
      </div>
      <div className="dashboard-columns">
        <Panel title="Upcoming reminders" subtitle="Your next scheduled nudges" action={<Link to="/reminders" className="text-link">All reminders <ArrowUpRight size={14}/></Link>}>
          {upcomingReminders.length ? <div className="stack-list">{upcomingReminders.map((r) => <div className="list-row" key={r.id}><div className="list-icon blue-soft"><Clock3 size={17}/></div><div className="list-main"><strong>{r.title}</strong><span>{formatDate(r.due_at)}</span></div><Badge tone="blue">Scheduled</Badge></div>)}</div> : <EmptyState icon={<Bell size={22}/>} title="No upcoming reminders" description="Create a reminder to keep something important on your radar." action={<Link to="/reminders" className="button button-secondary button-sm">Create reminder</Link>} />}
        </Panel>
        <Panel title="Needs your attention" subtitle="Important decisions waiting for you">
          {pendingApprovals.length ? <div className="stack-list">{pendingApprovals.slice(0, 4).map((a) => <Link to="/approvals" className="list-row list-row-link" key={a.id}><div className="list-icon amber-soft"><ShieldCheck size={17}/></div><div className="list-main"><strong>{a.title}</strong><span>{a.action_type.replaceAll('_', ' ')}</span></div><Badge tone="amber">Pending</Badge></Link>)}</div> : <EmptyState icon={<CheckCircle2 size={22}/>} title="Nothing waiting for approval" description="Important actions will appear here for your review." />}
        </Panel>
      </div>
      <div className="dashboard-columns bottom-columns">
        <Panel title="Knowledge insights" subtitle="Recently saved in your personal library" action={<Link to="/knowledge" className="text-link">Open knowledge <ArrowUpRight size={14}/></Link>}>
          {recentDocuments.length || recentNotes.length ? <div className="stack-list">{recentDocuments.map((doc: any) => <div className="list-row" key={`doc-${doc.id}`}><div className="list-icon blue-soft"><FileText size={17}/></div><div className="list-main"><strong>{doc.filename}</strong><span>Document · {doc.content_type || 'Uploaded file'}</span></div><Badge>Saved</Badge></div>)}{recentNotes.map(note => <div className="list-row" key={`note-${note.id}`}><div className="list-icon violet-soft"><BookOpen size={17}/></div><div className="list-main"><strong>{note.title}</strong><span>Note · {note.created_at ? formatDate(note.created_at) : 'Saved in your library'}</span></div><Badge>Saved</Badge></div>)}</div> : <EmptyState icon={<BookOpen size={22}/>} title="Your library is ready" description="Upload a document or create a note to build your personal knowledge base." action={<Link to="/knowledge" className="button button-secondary button-sm">Open knowledge base</Link>} />}
        </Panel>
        <Panel title="System pulse" subtitle="Live responses from Daykeeper services">
          <div className="system-list"><SystemRow label="FastAPI backend" ok={health} detail={health ? 'Responding normally' : 'Not reachable'} /><SystemRow label="Task service" ok={taskServiceOnline} detail={`${tasks.length} records returned`} /><SystemRow label="Reminder service" ok={reminderServiceOnline} detail={`${reminders.length} records returned`} /><SystemRow label="Research workspace" ok={researchServiceOnline} detail={`${jobs.length} recent jobs returned`} /></div>
          <div className="system-note"><Zap size={15}/> Status is based on actual API responses; external providers may need credentials.</div>
        </Panel>
      </div>
      <Panel title="Recent workspace activity" subtitle="Notifications from reminders, research and approvals" action={<Link to="/approvals" className="text-link">Open activity <ArrowUpRight size={14}/></Link>}>
        {notifications.length ? <div className="notification-list">{notifications.slice(0, 5).map(n => <div className="notification-row" key={n.id}><span className={`notification-mark ${n.is_read ? '' : 'notification-mark-unread'}`}/><div><strong>{n.title}</strong><p>{n.message}</p><small>{formatDate(n.created_at)}</small></div><Badge>{n.category}</Badge></div>)}</div> : <EmptyState icon={<FileText size={22}/>} title="No notifications yet" description="System activity and action requests will appear here." />}
      </Panel>
    </>}
  </>;
}

function StatCard({ label, value, sub, icon, tone }: { label: string; value: number; sub: string; icon: ReactNode; tone: string }) {
  return <div className="stat-card"><div className={`stat-icon ${tone}`}>{icon}</div><div className="stat-value">{value}</div><div className="stat-label">{label}</div><div className="stat-sub">{sub}</div></div>;
}
function SystemRow({ label, ok, detail }: { label: string; ok: boolean; detail: string }) {
  return <div className="system-row"><span className={`system-dot ${ok ? 'online' : 'offline'}`}/><div><strong>{label}</strong><small>{detail}</small></div><Badge tone={ok ? 'green' : 'red'}>{ok ? 'Online' : 'Offline'}</Badge></div>;
}
