import { FormEvent, useEffect, useState } from 'react';
import { CalendarDays, Check, CheckCircle2, Circle, Clock3, Flag, ListTodo, Plus, Target, Trash2 } from 'lucide-react';
import { api, formatDate, isoFromLocal, localDateInput } from '../lib/api';
import { Badge, Button, EmptyState, FieldRow, Input, InlineError, Loading, PageHeader, Panel, Select, Textarea } from '../components/ui';
import { useToast } from '../lib/toast';

type Task = { id: number; title: string; description?: string; due_at?: string | null; priority: string; status: string; category?: string };
type Goal = { id: number; title: string; description?: string; target_date?: string | null; status: string };
type Milestone = { id: number; title: string; status: string; target_date?: string | null };
type ScheduleItem = { id: number; task_id: number; planned_start: string; planned_end: string; status: string };
type DailyLog = { id: number; activity: string; activity_date: string; duration_minutes?: number; notes?: string };
type GoalProgress = { id: number; progress_value: number; note?: string | null; recorded_at: string };
type DailySummary = { date: string; planned_count: number; completed_count: number; partially_completed_count: number; postponed_count: number; total_minutes_recorded: number; planned_tasks: { task_id: number; title: string; planned_start: string; planned_end: string; actual_status: string }[] };

export default function ProductivityPage() {
  const toast = useToast();
  const [tab, setTab] = useState<'tasks' | 'goals' | 'calendar' | 'progress'>('tasks');
  const [tasks, setTasks] = useState<Task[]>([]);
  const [goals, setGoals] = useState<Goal[]>([]);
  const [schedule, setSchedule] = useState<ScheduleItem[]>([]);
  const [logs, setLogs] = useState<DailyLog[]>([]);
  const [milestones, setMilestones] = useState<Record<number, Milestone[]>>({});
  const [goalProgress, setGoalProgress] = useState<Record<number, GoalProgress[]>>({});
  const [progressForm, setProgressForm] = useState({ value: '', note: '' });
  const [dailySummary, setDailySummary] = useState<DailySummary | null>(null);
  const [selectedGoal, setSelectedGoal] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [taskForm, setTaskForm] = useState({ title: '', description: '', priority: 'medium', due: '' });
  const [goalForm, setGoalForm] = useState({ title: '', description: '', target_date: '' });
  const [milestoneForm, setMilestoneForm] = useState({ title: '', target_date: '' });
  const [scheduleForm, setScheduleForm] = useState({ task_id: '', start: '', end: '' });
  const [logForm, setLogForm] = useState({ activity: '', activity_date: localDateInput(), duration_minutes: '', notes: '' });

  async function load() {
    setLoading(true); setError('');
    const results = await Promise.allSettled([api.get<any>('/api/tasks'), api.get<any>('/api/goals'), api.get<any>('/api/schedule'), api.get<any>('/api/daily-logs'), api.get<DailySummary>('/api/daily-logs/summary')]);
    if (results[0].status === 'fulfilled') setTasks(results[0].value.tasks || []);
    if (results[1].status === 'fulfilled') setGoals(results[1].value.goals || []);
    if (results[2].status === 'fulfilled') setSchedule(results[2].value.schedule || []);
    if (results[3].status === 'fulfilled') setLogs(results[3].value.logs || []);
    if (results[4].status === 'fulfilled') setDailySummary(results[4].value);
    const failed = results.filter(x => x.status === 'rejected');
    if (failed.length) setError(`${failed.length} productivity endpoint(s) could not be loaded. ${failed.length === results.length ? 'Check the API connection.' : 'Some sections may be incomplete.'}`);
    setLoading(false);
  }
  useEffect(() => { void load(); }, []);

  async function createTask(e: FormEvent) {
    e.preventDefault();
    try {
      await api.post('/api/tasks', { title: taskForm.title, description: taskForm.description || null, priority: taskForm.priority, due_at: isoFromLocal(taskForm.due) });
      toast('Task created.', 'success'); setTaskForm({ title: '', description: '', priority: 'medium', due: '' }); await load();
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not create task.', 'error'); }
  }
  async function completeTask(id: number) { try { await api.post(`/api/tasks/${id}/complete`); toast('Task completed.', 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not complete task.', 'error'); } }
  async function deleteTask(id: number) { if (!window.confirm('Delete this task permanently?')) return; try { await api.delete(`/api/tasks/${id}`); toast('Task deleted.', 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not delete task.', 'error'); } }
  async function createGoal(e: FormEvent) {
    e.preventDefault();
    try { await api.post('/api/goals', { title: goalForm.title, description: goalForm.description || null, target_date: goalForm.target_date || null }); toast('Goal created.', 'success'); setGoalForm({ title: '', description: '', target_date: '' }); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not create goal.', 'error'); }
  }
  async function loadMilestones(goalId: number) {
    setSelectedGoal(goalId);
    try {
      const [milestoneResult, progressResult] = await Promise.all([
        api.get<any>(`/api/goals/${goalId}/milestones`),
        api.get<any>(`/api/goals/${goalId}/progress`),
      ]);
      setMilestones(current => ({ ...current, [goalId]: milestoneResult.milestones || [] }));
      setGoalProgress(current => ({ ...current, [goalId]: progressResult.history || [] }));
    }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not load goal details.', 'error'); }
  }
  async function createMilestone(e: FormEvent) {
    e.preventDefault(); if (!selectedGoal) return;
    try { await api.post(`/api/goals/${selectedGoal}/milestones`, { title: milestoneForm.title, target_date: milestoneForm.target_date || null }); toast('Milestone added.', 'success'); setMilestoneForm({ title: '', target_date: '' }); await loadMilestones(selectedGoal); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not add milestone.', 'error'); }
  }
  async function addGoalProgress(e: FormEvent) {
    e.preventDefault(); if (!selectedGoal) return;
    const value = Number(progressForm.value);
    if (!Number.isFinite(value) || value < 0 || value > 100) { toast('Progress must be between 0 and 100.', 'error'); return; }
    try {
      await api.post(`/api/goals/${selectedGoal}/progress`, { progress_value: value, note: progressForm.note || null });
      toast('Goal progress recorded.', 'success');
      setProgressForm({ value: '', note: '' });
      await loadMilestones(selectedGoal);
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not update goal progress.', 'error'); }
  }
  async function createSchedule(e: FormEvent) {
    e.preventDefault();
    try { await api.post('/api/schedule', { task_id: Number(scheduleForm.task_id), planned_start: isoFromLocal(scheduleForm.start), planned_end: isoFromLocal(scheduleForm.end) }); toast('Calendar entry created.', 'success'); setScheduleForm({ task_id: '', start: '', end: '' }); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not create schedule entry.', 'error'); }
  }
  async function deleteSchedule(id: number) { try { await api.delete(`/api/schedule/${id}`); toast('Schedule entry removed.', 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not remove entry.', 'error'); } }
  async function createLog(e: FormEvent) {
    e.preventDefault();
    try { await api.post('/api/daily-logs', { activity: logForm.activity, activity_date: logForm.activity_date, duration_minutes: logForm.duration_minutes ? Number(logForm.duration_minutes) : null, notes: logForm.notes || null }); toast('Daily activity saved.', 'success'); setLogForm(v => ({ ...v, activity: '', duration_minutes: '', notes: '' })); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not save activity.', 'error'); }
  }

  const activeTasks = tasks.filter(t => !['completed', 'cancelled'].includes(t.status));
  const completedTasks = tasks.filter(t => t.status === 'completed');
  return <>
    <PageHeader title="Productivity" description="Tasks, goals, milestones, calendar and your daily progress." action={<Button variant="secondary" onClick={() => void load()}><Clock3 size={16}/> Refresh</Button>} />
    {error && <InlineError message={error}/>}
    <div className="section-tabs">{([['tasks','Tasks'],['goals','Goals & milestones'],['calendar','Calendar'],['progress','Daily progress']] as const).map(([key,label]) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{label}</button>)}</div>
    {loading ? <Loading/> : <>
      {tab === 'tasks' && <div className="content-two-column"><Panel title="Your tasks" subtitle={`${activeTasks.length} open · ${completedTasks.length} completed`}><div className="task-list">{tasks.length ? tasks.map(task => <div className="task-row" key={task.id}><button className={`task-round ${task.status === 'completed' ? 'done' : ''}`} onClick={() => task.status !== 'completed' && void completeTask(task.id)} title="Mark complete">{task.status === 'completed' ? <Check size={15}/> : <Circle size={18}/>}</button><div className="task-row-main"><strong className={task.status === 'completed' ? 'line-through' : ''}>{task.title}</strong><span>{task.due_at ? `Due ${formatDate(task.due_at)}` : 'No due date'}{task.category ? ` · ${task.category}` : ''}</span></div><Badge tone={task.priority === 'high' ? 'red' : task.status === 'completed' ? 'green' : 'neutral'}>{task.priority} · {task.status}</Badge><button className="icon-button subtle-danger" onClick={() => void deleteTask(task.id)} title="Delete task"><Trash2 size={15}/></button></div>) : <EmptyState icon={<ListTodo size={22}/>} title="No tasks yet" description="Add your first task to start organizing your day."/>}</div></Panel>
        <Panel title="Add a task" subtitle="Create a task directly in your Daykeeper workspace"><form className="form-stack" onSubmit={createTask}><Input label="Task title" placeholder="e.g. Review Python functions" value={taskForm.title} onChange={e => setTaskForm(v => ({ ...v, title: e.target.value }))} required/><Textarea label="Description" placeholder="Optional details" value={taskForm.description} onChange={e => setTaskForm(v => ({ ...v, description: e.target.value }))} rows={3}/><FieldRow><Select label="Priority" value={taskForm.priority} onChange={e => setTaskForm(v => ({ ...v, priority: e.target.value }))}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></Select><Input label="Due date" type="datetime-local" value={taskForm.due} onChange={e => setTaskForm(v => ({ ...v, due: e.target.value }))}/></FieldRow><Button type="submit" disabled={!taskForm.title.trim()}><Plus size={16}/> Create task</Button></form></Panel></div>}
      {tab === 'goals' && <div className="content-two-column"><div className="stack-gap"><Panel title="Goals" subtitle="Longer-term outcomes you're working toward">{goals.length ? <div className="goal-list">{goals.map(goal => <div className={`goal-card ${selectedGoal === goal.id ? 'selected' : ''}`} key={goal.id}><div className="goal-card-top"><div className="list-icon violet-soft"><Target size={17}/></div><Badge tone={goal.status === 'completed' ? 'green' : 'blue'}>{goal.status}</Badge></div><h3>{goal.title}</h3>{goal.description && <p>{goal.description}</p>}<div className="goal-card-bottom"><span>{goal.target_date ? `Target ${formatDate(goal.target_date, { dateStyle: 'medium' })}` : 'No target date'}</span><Button size="sm" variant="secondary" onClick={() => void loadMilestones(goal.id)}>Milestones</Button></div>{selectedGoal === goal.id && <div className="milestone-area">
          <div className="goal-progress-heading"><strong>Progress history</strong>{goalProgress[goal.id]?.length ? <Badge tone="green">Latest {goalProgress[goal.id][goalProgress[goal.id].length - 1].progress_value}%</Badge> : <Badge>Not recorded</Badge>}</div>
          {goalProgress[goal.id]?.length ? <><div className="progress-track"><span style={{ width: `${Math.min(100, Math.max(0, goalProgress[goal.id][goalProgress[goal.id].length - 1].progress_value))}%` }}/></div><p className="muted small-text">{goalProgress[goal.id][goalProgress[goal.id].length - 1].note || 'Latest recorded goal progress'} · {formatDate(goalProgress[goal.id][goalProgress[goal.id].length - 1].recorded_at)}</p></> : <p className="muted">No progress has been recorded for this goal.</p>}
          <form className="inline-create goal-progress-form" onSubmit={addGoalProgress}><Input aria-label="Progress percentage" placeholder="Progress %" type="number" min="0" max="100" step="0.1" value={progressForm.value} onChange={e => setProgressForm(v => ({ ...v, value: e.target.value }))} required/><Input aria-label="Progress note" placeholder="Progress note (optional)" value={progressForm.note} onChange={e => setProgressForm(v => ({ ...v, note: e.target.value }))}/><Button size="sm" type="submit" disabled={!progressForm.value}>Update progress</Button></form>
          <div className="goal-progress-heading"><strong>Milestones</strong></div>
          {(milestones[goal.id] || []).map(item => <div className="milestone-row" key={item.id}><span className="milestone-dot"/><span>{item.title}</span><Badge tone={item.status === 'completed' ? 'green' : 'neutral'}>{item.status}</Badge></div>)}
          {!milestones[goal.id]?.length && <p className="muted">No milestones added yet.</p>}
          <form className="inline-create" onSubmit={createMilestone}><Input aria-label="Milestone title" placeholder="Add a milestone" value={milestoneForm.title} onChange={e => setMilestoneForm(v => ({ ...v, title: e.target.value }))} required/><Input aria-label="Milestone date" type="date" value={milestoneForm.target_date} onChange={e => setMilestoneForm(v => ({ ...v, target_date: e.target.value }))}/><Button size="sm" type="submit"><Plus size={14}/> Add</Button></form>
        </div>}</div>)}</div> : <EmptyState icon={<Target size={22}/>} title="No goals defined" description="Create a goal and break it into smaller milestones."/>}</Panel></div>
        <Panel title="Create a goal" subtitle="Define an outcome and target date"><form className="form-stack" onSubmit={createGoal}><Input label="Goal title" placeholder="e.g. Build a portfolio project" value={goalForm.title} onChange={e => setGoalForm(v => ({ ...v, title: e.target.value }))} required/><Textarea label="Description" placeholder="What does success look like?" value={goalForm.description} onChange={e => setGoalForm(v => ({ ...v, description: e.target.value }))} rows={3}/><Input label="Target date" type="date" value={goalForm.target_date} onChange={e => setGoalForm(v => ({ ...v, target_date: e.target.value }))}/><Button type="submit" disabled={!goalForm.title.trim()}><Plus size={16}/> Create goal</Button></form></Panel></div>}
      {tab === 'calendar' && <div className="content-two-column"><Panel title="Scheduled work" subtitle="Calendar entries returned by your schedule API">{schedule.length ? <div className="stack-list">{schedule.slice().sort((a,b)=>new Date(a.planned_start).getTime()-new Date(b.planned_start).getTime()).map(item => { const task = tasks.find(t => t.id === item.task_id); return <div className="list-row" key={item.id}><div className="list-icon blue-soft"><CalendarDays size={17}/></div><div className="list-main"><strong>{task?.title || `Task #${item.task_id}`}</strong><span>{formatDate(item.planned_start)} – {formatDate(item.planned_end, { hour: 'numeric', minute: '2-digit' })}</span></div><Badge>{item.status}</Badge><button className="icon-button subtle-danger" onClick={() => void deleteSchedule(item.id)}><Trash2 size={15}/></button></div>; })}</div> : <EmptyState icon={<CalendarDays size={22}/>} title="No calendar entries" description="Schedule one of your tasks into an available time slot."/>}</Panel><Panel title="Schedule a task" subtitle="Add a planned start and end time"><form className="form-stack" onSubmit={createSchedule}><Select label="Task" value={scheduleForm.task_id} onChange={e => setScheduleForm(v => ({ ...v, task_id: e.target.value }))} required><option value="">Choose a task</option>{tasks.map(t => <option key={t.id} value={t.id}>{t.title}</option>)}</Select><Input label="Start" type="datetime-local" value={scheduleForm.start} onChange={e => setScheduleForm(v => ({ ...v, start: e.target.value }))} required/><Input label="End" type="datetime-local" value={scheduleForm.end} onChange={e => setScheduleForm(v => ({ ...v, end: e.target.value }))} required/><Button type="submit" disabled={!scheduleForm.task_id || !scheduleForm.start || !scheduleForm.end}><Plus size={16}/> Add to calendar</Button></form></Panel></div>}
      {tab === 'progress' && <div className="stack-gap">{dailySummary && <Panel title="Today's summary" subtitle={formatDate(dailySummary.date, { dateStyle: 'full' })}><div className="stats-grid compact-stats"><div className="stat-card"><span>Planned</span><strong>{dailySummary.planned_count}</strong></div><div className="stat-card"><span>Completed</span><strong>{dailySummary.completed_count}</strong></div><div className="stat-card"><span>Partial / postponed</span><strong>{dailySummary.partially_completed_count + dailySummary.postponed_count}</strong></div><div className="stat-card"><span>Time recorded</span><strong>{Math.floor(dailySummary.total_minutes_recorded / 60)}h {dailySummary.total_minutes_recorded % 60}m</strong></div></div>{dailySummary.planned_tasks.length > 0 && <div className="stack-list summary-planned-list">{dailySummary.planned_tasks.map(item => <div className="list-row" key={item.task_id}><div className="list-main"><strong>{item.title}</strong><span>{formatDate(item.planned_start)} – {formatDate(item.planned_end, { hour: 'numeric', minute: '2-digit' })}</span></div><Badge tone={item.actual_status === 'completed' ? 'green' : item.actual_status === 'postponed' ? 'amber' : 'neutral'}>{item.actual_status.replaceAll('_', ' ')}</Badge></div>)}</div>}</Panel>}<div className="content-two-column"><Panel title="Daily activity log" subtitle={`${logs.length} recorded activities`}><div className="stack-list">{logs.length ? logs.map(log => <div className="list-row" key={log.id}><div className="list-icon green-soft"><CheckCircle2 size={17}/></div><div className="list-main"><strong>{log.activity}</strong><span>{formatDate(log.activity_date, { dateStyle: 'medium' })}{log.duration_minutes ? ` · ${log.duration_minutes} min` : ''}</span>{log.notes && <small>{log.notes}</small>}</div></div>) : <EmptyState icon={<ActivityIcon/>} title="No activity recorded" description="Log completed work or personal study sessions to review your progress."/>}</div></Panel><Panel title="Log an activity" subtitle="Record time spent on something meaningful"><form className="form-stack" onSubmit={createLog}><Input label="Activity" placeholder="e.g. Studied database indexing" value={logForm.activity} onChange={e => setLogForm(v => ({ ...v, activity: e.target.value }))} required/><FieldRow><Input label="Date" type="date" value={logForm.activity_date} onChange={e => setLogForm(v => ({ ...v, activity_date: e.target.value }))} required/><Input label="Duration (minutes)" type="number" min="1" value={logForm.duration_minutes} onChange={e => setLogForm(v => ({ ...v, duration_minutes: e.target.value }))}/></FieldRow><Textarea label="Notes" placeholder="Optional details" rows={3} value={logForm.notes} onChange={e => setLogForm(v => ({ ...v, notes: e.target.value }))}/><Button type="submit" disabled={!logForm.activity.trim()}><Plus size={16}/> Save activity</Button></form></Panel></div></div>}
    </>}
  </>;
}
function ActivityIcon() { return <Flag size={22}/>; }
