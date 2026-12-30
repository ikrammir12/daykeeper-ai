import { useState } from 'react';
import Shell from '../components/Shell';
import { Bar, Box, Empty, Field, FormDialog, FormSpec, Icon, Modal, PRIORITY, Stat } from '../components/ui';
import { api, dayKey, formatDay, formatTime, isoFromLocal, localDateInput, localDateTimeInput } from '../lib/api';
import { useAction, useData } from '../lib/data';
import { byPriority, isOpen, Schedule, Task } from '../lib/types';

type Goal = { id: number; title: string; description?: string; target_date?: string | null; status: string };
type Milestone = { id: number; title: string; status: string; target_date?: string | null };
type GoalInfo = { milestones: Milestone[]; history: { progress_value: number; recorded_at: string }[] };
const COLUMNS = [['pending', 'To Do'], ['in_progress', 'In Progress'], ['completed', 'Completed']] as const;
const column = (t: Task) => t.status === 'completed' ? 'completed' : ['in_progress', 'partially_completed'].includes(t.status) ? 'in_progress' : 'pending';

export default function Productivity() {
  const { data, loading, error, reload } = useData<any>({ tasks: '/api/tasks', goals: '/api/goals', schedule: '/api/schedule', reminders: '/api/reminders', summary: '/api/daily-logs/summary', logs: '/api/daily-logs' });
  const [info, setInfo] = useState<Record<number, GoalInfo>>({});
  const [form, setForm] = useState<FormSpec | null>(null);
  const [goalOpen, setGoalOpen] = useState<number | null>(null);
  const [week, setWeek] = useState(0);
  const [over, setOver] = useState('');
  const run = useAction(reload);

  const tasks: Task[] = (data.tasks?.tasks || []).filter((t: Task) => t.status !== 'cancelled');
  const goals: Goal[] = data.goals?.goals || [];
  const schedule: Schedule[] = data.schedule?.schedule || [];
  const done = tasks.filter(t => t.status === 'completed');
  const open = tasks.filter(isOpen).sort(byPriority);
  const overall = tasks.length ? Math.round(tasks.reduce((sum, t) => sum + (t.status === 'completed' ? 100 : t.progress), 0) / tasks.length) : 0;

  async function loadGoal(id: number) {
    const [m, p] = await Promise.all([api.get<any>(`/api/goals/${id}/milestones`), api.get<any>(`/api/goals/${id}/progress`)]);
    setInfo(c => ({ ...c, [id]: { milestones: m.milestones || [], history: p.history || [] } }));
  }
  const ids = goals.map(g => g.id).join();
  const [loadedIds, setLoadedIds] = useState('');
  if (ids && ids !== loadedIds) { setLoadedIds(ids); goals.forEach(g => void loadGoal(g.id).catch(() => undefined)); }
  const goalPercent = (g: Goal) => {
    const d = info[g.id];
    if (g.status === 'completed') return 100;
    if (d?.history.length) return Math.round(d.history[d.history.length - 1].progress_value);
    return d?.milestones.length ? Math.round(100 * d.milestones.filter(m => m.status === 'completed').length / d.milestones.length) : 0;
  };

  function taskForm(task?: Task, status = 'pending') {
    const fields: Field[] = [
      { name: 'title', label: 'Title', required: true, value: task?.title },
      { name: 'description', label: 'Description', type: 'textarea', value: task?.description || '' },
      { name: 'priority', label: 'Priority', value: task?.priority || 'medium', options: [['high', 'High'], ['medium', 'Medium'], ['low', 'Low']] },
      { name: 'category', label: 'Category', value: task?.category || '' },
      { name: 'due', label: 'Due', type: 'datetime-local', value: localDateTimeInput(task?.due_at) },
    ];
    if (task) fields.push({ name: 'progress', label: 'Progress (%)', type: 'number', value: String(task.progress) });
    setForm({
      title: task ? 'Edit task' : 'Create task', submit: task ? 'Save task' : 'Create task', fields,
      extra: task && <button type="button" className="btn no" onClick={() => { if (window.confirm('Delete this task permanently?')) void run(() => api.delete(`/api/tasks/${task.id}`), 'Task deleted').then(() => setForm(null)); }}>Delete</button>,
      onSubmit: v => run(async () => {
        const body = { title: v.title, description: v.description || null, priority: v.priority, category: v.category || null, due_at: isoFromLocal(v.due) };
        if (task) await api.patch(`/api/tasks/${task.id}`, { ...body, progress: Math.max(0, Math.min(100, Number(v.progress) || 0)) });
        else {
          const created = await api.post<Task>('/api/tasks', body);
          if (status !== 'pending') await api.patch(`/api/tasks/${created.id}`, { status });
        }
      }, task ? 'Task saved' : 'Task created'),
    });
  }
  const move = (id: number, status: string) => { const t = tasks.find(x => x.id === id); if (t && column(t) !== status) void run(() => api.patch(`/api/tasks/${id}`, { status })); };

  const goalForm = () => setForm({
    title: 'Create goal', submit: 'Create goal',
    fields: [{ name: 'title', label: 'Goal', required: true }, { name: 'description', label: 'What does success look like?', type: 'textarea' }, { name: 'target', label: 'Target date', type: 'date' }],
    onSubmit: v => run(() => api.post('/api/goals', { title: v.title, description: v.description || null, target_date: v.target || null }), 'Goal created'),
  });
  const scheduleForm = () => setForm({
    title: 'Schedule a study session', submit: 'Add to calendar',
    fields: [{ name: 'task', label: 'Task', required: true, options: open.map(t => [String(t.id), t.title]) }, { name: 'start', label: 'Start', type: 'datetime-local', required: true }, { name: 'end', label: 'End', type: 'datetime-local', required: true }],
    onSubmit: v => run(() => api.post('/api/schedule', { task_id: Number(v.task), planned_start: isoFromLocal(v.start), planned_end: isoFromLocal(v.end) }), 'Added to calendar'),
  });
  const logForm = () => setForm({
    title: 'Log an activity', submit: 'Save activity',
    fields: [{ name: 'activity', label: 'Activity', required: true }, { name: 'date', label: 'Date', type: 'date', value: localDateInput(), required: true }, { name: 'minutes', label: 'Minutes', type: 'number' }, { name: 'notes', label: 'Notes', type: 'textarea' }],
    onSubmit: v => run(() => api.post('/api/daily-logs', { activity: v.activity, activity_date: v.date, duration_minutes: v.minutes ? Number(v.minutes) : null, notes: v.notes || null }), 'Activity saved'),
  });

  const monday = new Date();
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7) + week * 7);
  const days = Array.from({ length: 7 }, (_, i) => new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + i));
  const events = [
    ...schedule.map(s => ({ key: `s${s.id}`, at: s.planned_start, title: tasks.find(t => t.id === s.task_id)?.title || 'Scheduled work', study: true, id: s.id })),
    ...(data.reminders?.reminders || []).filter((r: any) => r.status === 'scheduled').map((r: any) => ({ key: `r${r.id}`, at: r.due_at, title: r.title, study: false, id: r.id })),
  ].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));

  const today = dayKey(new Date());
  const doneToday = done.filter(t => t.completed_at && dayKey(new Date(t.completed_at)) === today).length;
  const totalToday = doneToday + open.filter(t => !t.due_at || dayKey(new Date(t.due_at)) <= today).length;
  const summary = data.summary;
  const selected = goals.find(g => g.id === goalOpen);

  return <Shell title="Productivity">
    <main className="prod">
      <div className="ph">
        <div><h1>My Productivity</h1><p className="sub">Organize your goals, manage your tasks and track your progress.</p></div>
        <div className="acts"><button className="goal" onClick={goalForm}><Icon name="plus" size={14} />Create Goal</button><button className="create" onClick={() => taskForm()}><Icon name="plus" />Create Task</button></div>
      </div>
      {error && <p className="err">{error}</p>}
      <div className="cards">
        <Stat label="Total Tasks" value={tasks.length} sub="all time" icon="task" />
        <Stat label="Completed Tasks" value={done.length} sub={`${open.length} remaining`} icon="check" />
        <Stat label="Active Goals" value={goals.filter(g => g.status === 'active').length} sub="long-term" icon="target" />
        <Stat label="Overall Progress" value={`${overall}%`} sub={`${done.length} of ${tasks.length}`} icon="chart" />
      </div>
      <div className="grid">
        <div className="col">
          <Box title="TASK MANAGEMENT">
            <div className="tg th"><span /><span>Task</span><span>Category</span><span>Priority</span><span>Due</span><span>Progress</span></div>
            <div className="scroll">
              {[...open, ...done].map(t => <div className="tg" key={t.id}>
                <input type="checkbox" checked={t.status === 'completed'} aria-label={`Complete: ${t.title}`} onChange={() => move(t.id, t.status === 'completed' ? 'pending' : 'completed')} />
                <button className={`link ${t.status === 'completed' ? 'done' : ''}`} onClick={() => taskForm(t)}>{t.title}</button>
                <small>{t.category || '—'}</small><span className={`pri ${PRIORITY[t.priority]}`}>{t.priority}</span><small>{t.due_at ? formatDay(t.due_at) : '—'}</small>
                <span className="pg"><Bar value={t.progress} /><small>{t.progress}%</small></span>
              </div>)}
            </div>
            {!tasks.length && <Empty>{loading ? 'Loading…' : 'No tasks yet. Create your first one.'}</Empty>}
          </Box>
          <Box title="KANBAN BOARD">
            <div className="kan">{COLUMNS.map(([key, name]) => {
              const items = (key === 'completed' ? done : open.filter(t => column(t) === key));
              return <div key={key} className={`kc ${over === key ? 'over' : ''}`} onDragOver={e => { e.preventDefault(); setOver(key); }} onDragLeave={() => setOver('')} onDrop={e => { setOver(''); move(Number(e.dataTransfer.getData('text')), key); }}>
                <h3><span>{name}</span><span className="muted">{items.length}</span></h3>
                <div className="scroll col" style={{ gap: 6 }}>{items.map(t => <button className="tk" key={t.id} draggable onDragStart={e => e.dataTransfer.setData('text', String(t.id))} onClick={() => taskForm(t)}>{t.title}<small>{t.category || 'General'} · {t.priority}</small></button>)}</div>
                {key !== 'completed' ? <button className="more" onClick={() => taskForm(undefined, key)}>+ Add task</button> : <div className="more">Drag finished work here</div>}
              </div>;
            })}</div>
          </Box>
          <Box>
            <div className="legend"><h2>{week === 0 ? 'THIS WEEK' : `WEEK OF ${formatDay(days[0].toISOString()).toUpperCase()}`}</h2>
              <span className="row-btns"><button className="btn" aria-label="Previous week" onClick={() => setWeek(w => w - 1)}>‹</button><button className="btn" aria-label="Next week" onClick={() => setWeek(w => w + 1)}>›</button><button className="btn" disabled={!open.length} onClick={scheduleForm}>Schedule session</button></span></div>
            <small>Solid: study session · Dashed: commitment</small>
            <div className="week">{days.map(d => <div className="day" key={dayKey(d)}>
              <span className={dayKey(d) === today ? 'today' : ''}>{d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric' })}</span>
              {events.filter(e => dayKey(new Date(e.at)) === dayKey(d)).map(e => e.study
                ? <button className="se" key={e.key} title="Remove from calendar" onClick={() => { if (window.confirm(`Remove "${e.title}" from the calendar?`)) void run(() => api.delete(`/api/schedule/${e.id}`), 'Removed'); }}><small>{formatTime(e.at)}</small>{e.title}</button>
                : <div className="se cm" key={e.key}><small>{formatTime(e.at)}</small>{e.title}</div>)}
            </div>)}</div>
          </Box>
        </div>
        <div className="col">
          <Box title="DAILY PROGRESS">
            <div className="ring">
              <svg width="96" height="96" viewBox="0 0 96 96" role="img" aria-label={`${doneToday} of ${totalToday} tasks done today`}>
                <circle cx="48" cy="48" r="40" fill="none" stroke="#262A44" strokeWidth="9" />
                <circle cx="48" cy="48" r="40" fill="none" stroke="#8B5CF6" strokeWidth="9" strokeLinecap="round" strokeDasharray={`${totalToday ? (251.3 * doneToday) / totalToday : 0} 251.3`} transform="rotate(-90 48 48)" />
                <text x="48" y="54" textAnchor="middle" fill="#EEF0FA" fontSize="20" fontWeight="600">{doneToday}/{totalToday}</text>
              </svg>
              <p>{doneToday} tasks done today<br /><span className="muted">{open.length} priorities remaining</span></p>
            </div>
            {open.slice(0, 4).map(t => <div className="row" key={t.id}><span className={`pri ${PRIORITY[t.priority]}`}>{t.priority}</span><span>{t.title}</span></div>)}
            {summary && <p className="empty">{summary.planned_count} planned · {summary.total_minutes_recorded} minutes recorded</p>}
            <button className="btn" onClick={logForm}>Log activity</button>
            {(data.logs?.logs || []).slice(0, 3).map((l: any) => <div className="row" key={l.id}><Icon name="check" size={14} /><span>{l.activity}</span></div>)}
          </Box>
          <Box title="GOALS AND MILESTONES">
            {goals.map(g => <div className="gl" key={g.id}>
              <div><button className="link" onClick={() => setGoalOpen(g.id)}>{g.title}</button><strong>{goalPercent(g)}%</strong></div>
              <Bar value={goalPercent(g)} />
              <small>{info[g.id]?.milestones.find(m => m.status !== 'completed')?.title ? `Next: ${info[g.id].milestones.find(m => m.status !== 'completed')!.title}` : 'Open to add milestones'}</small>
            </div>)}
            {!goals.length && <Empty>No goals yet. Use Create Goal.</Empty>}
          </Box>
        </div>
      </div>
    </main>
    {selected && !form && <Modal title={selected.title} onClose={() => setGoalOpen(null)}>
      {selected.description && <p>{selected.description}</p>}
      {(info[selected.id]?.milestones || []).map(m => <label key={m.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <input type="checkbox" style={{ minHeight: 0 }} checked={m.status === 'completed'} onChange={() => void run(async () => { await api.patch(`/api/milestones/${m.id}`, { status: m.status === 'completed' ? 'pending' : 'completed' }); await loadGoal(selected.id); })} />{m.title}
      </label>)}
      <div className="row-btns">
        <button className="btn" onClick={() => setForm({ title: 'Add milestone', submit: 'Add milestone', fields: [{ name: 'title', label: 'Milestone', required: true }, { name: 'date', label: 'Target date', type: 'date' }], onSubmit: v => run(async () => { await api.post(`/api/goals/${selected.id}/milestones`, { title: v.title, target_date: v.date || null }); await loadGoal(selected.id); }, 'Milestone added') })}>Add milestone</button>
        <button className="btn" onClick={() => setForm({ title: 'Record progress', submit: 'Save progress', fields: [{ name: 'value', label: 'Progress (%)', type: 'number', required: true }, { name: 'note', label: 'Note' }], onSubmit: v => run(async () => { await api.post(`/api/goals/${selected.id}/progress`, { progress_value: Number(v.value), note: v.note || null }); await loadGoal(selected.id); }, 'Progress saved') })}>Record progress</button>
        <button className="btn yes" onClick={() => void run(() => api.patch(`/api/goals/${selected.id}`, { status: 'completed' }), 'Goal completed').then(() => setGoalOpen(null))}>Complete goal</button>
      </div>
    </Modal>}
    {form && <FormDialog spec={form} onClose={() => setForm(null)} />}
  </Shell>;
}
