import { Link, useNavigate } from 'react-router-dom';
import Shell from '../components/Shell';
import Timeline from '../components/Timeline';
import { Bar, Box, Empty, Icon, IconName, PRIORITY, Stat } from '../components/ui';
import { dayKey, formatDate, formatDay, formatTime } from '../lib/api';
import { useData } from '../lib/data';
import { Approval, byPriority, isOpen, isPending, Job, Reminder, Schedule, Task } from '../lib/types';

export default function Overview() {
  const navigate = useNavigate();
  const { data, loading, error } = useData<any>({
    prefs: '/api/preferences', tasks: '/api/tasks', reminders: '/api/reminders', schedule: '/api/schedule', approvals: '/api/approvals?limit=50',
    documents: '/api/documents', notes: '/api/notes', memories: '/api/memories', conversations: '/api/conversations', research: '/api/research/jobs?limit=8',
  });
  const tasks: Task[] = data.tasks?.tasks || [];
  const reminders: Reminder[] = data.reminders?.reminders || [];
  const schedule: Schedule[] = data.schedule?.schedule || [];
  const approvals: Approval[] = data.approvals?.approvals || [];
  const documents: any[] = data.documents?.documents || [];
  const notes: any[] = data.notes?.notes || [];
  const memories: any[] = data.memories?.memories || [];
  const conversations: any[] = data.conversations?.conversations || [];
  const jobs: Job[] = data.research?.jobs || [];

  const open = tasks.filter(isOpen).sort(byPriority);
  const pending = approvals.filter(isPending);
  const upcoming = reminders.filter(r => r.status === 'scheduled').sort((a, b) => Date.parse(a.due_at) - Date.parse(b.due_at));
  const today = dayKey(new Date());
  const isToday = (v: string) => dayKey(new Date(v)) === today;
  const blocks = [
    ...schedule.filter(s => isToday(s.planned_start)).map(s => ({ id: `s${s.id}`, title: tasks.find(t => t.id === s.task_id)?.title || 'Scheduled work', start: s.planned_start, end: s.planned_end })),
    ...upcoming.filter(r => isToday(r.due_at)).map(r => ({ id: `r${r.id}`, title: r.title, start: r.due_at, end: new Date(Date.parse(r.due_at) + 30 * 60000).toISOString() })),
  ].sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
  const activity = ([
    ...jobs.map(j => ({ at: j.created_at || '', icon: 'search', text: `Researched: ${j.query}` })),
    ...tasks.map(t => ({ at: t.created_at || '', icon: 'task', text: `Created task: ${t.title}` })),
    ...memories.map(m => ({ at: m.created_at || '', icon: 'book', text: `Saved memory: ${m.title}` })),
    ...reminders.map(r => ({ at: r.created_at || '', icon: 'bell', text: `Scheduled: ${r.title}` })),
  ] as { at: string; icon: IconName; text: string }[]).filter(a => a.at).sort((a, b) => Date.parse(b.at) - Date.parse(a.at)).slice(0, 4);
  const library = [
    ...documents.map(d => ({ key: `d${d.id}`, icon: 'doc' as IconName, text: d.filename, at: d.created_at })),
    ...notes.map(n => ({ key: `n${n.id}`, icon: 'note' as IconName, text: `Note: ${n.title}`, at: n.created_at })),
  ].sort((a, b) => Date.parse(b.at) - Date.parse(a.at)).slice(0, 4);
  const hour = new Date().getHours();
  const name = data.prefs?.display_name?.split(' ')[0];

  return <Shell title="Overview">
    <main className="dash">
      <div><h1>Good {hour < 12 ? 'morning' : hour < 17 ? 'afternoon' : 'evening'}{name ? `, ${name}` : ''}.</h1><p className="sub">Here’s what’s happening in your workspace today.</p></div>
      {error && <p className="err">{error}</p>}
      <div className="cards">
        <Stat label="Pending Tasks" value={open.length} sub={`${open.filter(t => t.priority === 'high').length} high priority`} icon="task" />
        <Stat label="Upcoming Reminders" value={upcoming.length} sub={upcoming[0] ? `Next ${formatTime(upcoming[0].due_at)}` : 'None scheduled'} icon="bell" />
        <Stat label="Saved Knowledge" value={documents.length + notes.length + memories.length} sub={`${documents.length} documents`} icon="book" />
        <Stat label="Pending Approvals" value={pending.length} sub={pending[0]?.title.slice(0, 22) || 'All clear'} icon="shield" />
      </div>
      <Box title="TODAY’S PRIORITIES">
        {open.slice(0, 4).map(t => <div className="task" key={t.id}><span className={`pri ${PRIORITY[t.priority]}`}>{t.priority}</span><span>{t.title}</span><Bar value={t.progress} /><small>{t.progress}%</small><small>{t.due_at ? formatDay(t.due_at) : 'No date'}</small></div>)}
        {!open.length && <Empty>{loading ? 'Loading…' : <>No open tasks. <Link to="/productivity">Create one</Link></>}</Empty>}
      </Box>
      <Box title="UPCOMING SCHEDULE"><Timeline blocks={blocks} /></Box>
      <div className="two">
        <Box title="RECENT AI ACTIVITY">
          {activity.map((a, i) => <div className="row" key={i}><Icon name={a.icon} size={16} /><span>{a.text}</span><small>{formatDay(a.at)}</small></div>)}
          {!activity.length && <Empty>Daykeeper’s recent work will appear here.</Empty>}
        </Box>
        <Box title="KNOWLEDGE INSIGHTS">
          {library.map(d => <div className="row" key={d.key}><Icon name={d.icon} size={16} /><span>{d.text}</span><small>{formatDay(d.at)}</small></div>)}
          {!library.length && <Empty><Link to="/knowledge">Upload a document</Link> to start your library.</Empty>}
        </Box>
      </div>
    </main>
    <aside aria-label="Today">
      <h2>TODAY’S AGENDA</h2>
      <ul>{blocks.slice(0, 4).map(b => <li key={b.id}><b style={{ background: '#A78BFA' }} /><div><p>{formatTime(b.start)} · {b.title}</p></div></li>)}</ul>
      {!blocks.length && <Empty>A clear day.</Empty>}
      <h2>UPCOMING REMINDERS</h2>
      <ul>{upcoming.slice(0, 3).map(r => <li key={r.id}><b style={{ background: '#22D3EE' }} /><div><p>{r.title}</p><small>{formatDate(r.due_at)}</small></div></li>)}</ul>
      {!upcoming.length && <Empty>No reminders scheduled.</Empty>}
      <h2>RECENT CONVERSATIONS</h2>
      <ul>{conversations.slice(0, 2).map(c => <li key={c.id}><b style={{ background: '#A78BFA' }} /><Link to={`/assistant?conversation_id=${c.id}`}><p>{c.title}</p><small>{formatDay(c.updated_at)}</small></Link></li>)}</ul>
      {!conversations.length && <Empty>No conversations yet.</Empty>}
      <h2>ASSISTANT STATUS</h2>
      <div className="box stat"><p><i />{error ? 'Some services are unreachable' : 'Ready when you are'}</p><button className="talk" onClick={() => navigate('/assistant')}>Talk to Daykeeper</button></div>
    </aside>
  </Shell>;
}
