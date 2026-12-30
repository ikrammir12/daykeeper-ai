import { FormEvent, useState } from 'react';
import Shell from '../components/Shell';
import { Box, Empty, FormDialog, FormSpec, Icon, IconName, Stat } from '../components/ui';
import { api, dayKey, formatDay, formatTime, localDateInput, localDateTimeInput, isoFromLocal, zonedToIso } from '../lib/api';
import { useAction, useData } from '../lib/data';
import { useToast } from '../lib/toast';
import { useDictation } from '../lib/voice';
import type { Reminder } from '../lib/types';

const CATEGORIES: [string, string][] = [['personal', '#A78BFA'], ['study', '#22D3EE'], ['work', '#818CF8'], ['health', '#34D399'], ['other', '#FCD34D']];
const CHANNELS: [string, string][] = [['in_app', 'In-app'], ['voice', 'Voice'], ['email', 'Email'], ['desktop', 'Desktop']];
const RECURRENCE: [string, string][] = [['', 'Once'], ['DAILY', 'Daily'], ['WEEKLY', 'Weekly'], ['MONTHLY', 'Monthly']];
const title = (s: string) => s[0].toUpperCase() + s.slice(1);
const frequency = (rule?: string | null) => rule?.match(/FREQ=(\w+)/)?.[1] || '';
const ZONES = ['Asia/Karachi', 'UTC', 'Asia/Dubai', 'Europe/London', 'America/New_York'];

export default function Reminders() {
  const toast = useToast();
  const { data, loading, error, reload } = useData<any>({ reminders: '/api/reminders', settings: '/api/reminders/settings' });
  const run = useAction(reload);
  const [filter, setFilter] = useState('');
  const [form, setForm] = useState<FormSpec | null>(null);
  const tomorrow = () => { const d = new Date(); d.setDate(d.getDate() + 1); return dayKey(d); };
  const [draft, setDraft] = useState({ title: '', date: tomorrow(), time: '09:00', recurrence: '', channel: 'in_app', timezone: '', category: 'personal' });
  const set = (key: keyof typeof draft) => (e: { target: { value: string } }) => setDraft(d => ({ ...d, [key]: e.target.value }));

  const settings = data.settings;
  const zone = draft.timezone || settings?.timezone || 'Asia/Karachi';
  const all: Reminder[] = data.reminders?.reminders || [];
  const today = dayKey(new Date());
  const scheduled = all.filter(r => r.status === 'scheduled').sort((a, b) => Date.parse(a.due_at) - Date.parse(b.due_at));
  const recurring = scheduled.filter(r => r.recurrence_rule);
  const completed = all.filter(r => r.status === 'sent');
  const dueToday = scheduled.filter(r => dayKey(new Date(r.due_at)) === today);
  const timeline = [...completed.filter(r => dayKey(new Date(r.due_at)) === today), ...scheduled].filter(r => !filter || r.category === filter).sort((a, b) => Date.parse(a.due_at) - Date.parse(b.due_at));
  const next = scheduled.find(r => !filter || r.category === filter)?.id;

  const speak = useDictation(async text => {
    if (!text) return;
    const result = await api.post<any>('/api/reminders/from-text', { text });
    if (result.needs_clarification) toast(result.question || 'Say the exact date and time.', 'info');
    else { toast('Reminder scheduled', 'success'); await reload(); }
  });

  async function save(event: FormEvent) {
    event.preventDefault();
    const ok = await run(() => api.post('/api/reminders', {
      title: draft.title, due_at: zonedToIso(draft.date, draft.time, zone), timezone: zone, channel: draft.channel, category: draft.category,
      recurrence_rule: draft.recurrence ? `FREQ=${draft.recurrence};INTERVAL=1` : null,
    }), 'Reminder saved');
    if (ok) setDraft(d => ({ ...d, title: '' }));
  }
  const edit = (r: Reminder) => setForm({
    title: 'Edit reminder', submit: 'Save reminder',
    fields: [
      { name: 'title', label: 'Title', value: r.title, required: true }, { name: 'message', label: 'Message', type: 'textarea', value: r.message || '' },
      { name: 'category', label: 'Category', value: r.category, options: CATEGORIES.map(([c]) => [c, title(c)]) },
      { name: 'channel', label: 'Notification channel', value: r.channel, options: CHANNELS },
      { name: 'recurrence', label: 'Recurrence', value: frequency(r.recurrence_rule), options: RECURRENCE },
    ],
    onSubmit: v => run(() => api.patch(`/api/reminders/${r.id}`, { title: v.title, message: v.message || null, category: v.category, channel: v.channel, ...(v.recurrence !== frequency(r.recurrence_rule) ? { recurrence_rule: v.recurrence ? `FREQ=${v.recurrence};INTERVAL=1` : null } : {}) }), 'Reminder saved'),
  });
  const reschedule = (r: Reminder) => setForm({
    title: 'Reschedule', submit: 'Reschedule', fields: [{ name: 'due', label: 'New date and time', type: 'datetime-local', value: localDateTimeInput(r.due_at), required: true }],
    onSubmit: v => run(() => api.patch(`/api/reminders/${r.id}`, { due_at: isoFromLocal(v.due) }), 'Reminder rescheduled'),
  });
  const snooze = (r: Reminder) => setForm({
    title: 'Snooze', submit: 'Snooze', fields: [{ name: 'minutes', label: 'Snooze for', options: [['10', '10 minutes'], ['30', '30 minutes'], ['60', '1 hour'], ['1440', '1 day']] }],
    onSubmit: v => run(() => api.post(`/api/reminders/${r.id}/snooze`, { minutes: Number(v.minutes) }), 'Snoozed'),
  });
  const quiet = () => setForm({
    title: 'Quiet hours', submit: 'Save quiet hours',
    fields: [{ name: 'start', label: 'From', type: 'time', value: settings?.quiet_hours_start?.slice(0, 5) || '22:00', required: true }, { name: 'end', label: 'Until', type: 'time', value: settings?.quiet_hours_end?.slice(0, 5) || '07:00', required: true }],
    onSubmit: v => run(() => api.patch('/api/reminders/settings', { quiet_hours_enabled: true, quiet_hours_start: v.start, quiet_hours_end: v.end }), 'Quiet hours saved'),
  });

  const segment = (name: 'recurrence' | 'channel', options: [string, string][]) => <div className="seg">{options.map(([v, l]) => <label key={l}><input type="radio" name={name} checked={draft[name] === v} onChange={() => setDraft(d => ({ ...d, [name]: v }))} /><span>{l}</span></label>)}</div>;

  return <Shell title="Reminders">
    <main className="prod">
      <div className="ph">
        <div><h1>My Reminders</h1><p className="sub">Never lose track of what matters.</p></div>
        <div className="acts"><button className="create" onClick={() => void speak.toggle()}><Icon name="mic" />{speak.recording ? 'Stop and schedule' : 'Speak a Reminder'}</button></div>
      </div>
      {error && <p className="err">{error}</p>}
      <div className="cards">
        <Stat label="Upcoming" value={scheduled.length} sub={scheduled[0] ? `next ${formatTime(scheduled[0].due_at)}` : ''} icon="bell" />
        <Stat label="Due Today" value={dueToday.length} sub={formatDay(new Date().toISOString())} icon="clock" />
        <Stat label="Recurring" value={recurring.length} sub="active" icon="loop" />
        <Stat label="Completed" value={completed.length} sub="delivered" icon="check" />
      </div>
      <div className="rg">
        <Box title="REMINDER TIMELINE">
          <div style={{ maxHeight: 560, overflow: 'auto' }}>
            {timeline.map(r => {
              const done = r.status === 'sent';
              const soon = !done && Date.parse(r.due_at) - Date.now() < 3600_000;
              const status = done ? 'Completed' : soon ? 'Due soon' : r.recurrence_rule ? 'Recurring' : 'Scheduled';
              const actions: [string, IconName, () => void][] = [['Snooze', 'snooze', () => snooze(r)], ['Edit', 'note', () => edit(r)], ['Reschedule', 'calendar', () => reschedule(r)], ['Cancel', 'close', () => { if (window.confirm(`Cancel "${r.title}"?`)) void run(() => api.post(`/api/reminders/${r.id}/cancel`), 'Reminder cancelled'); }]];
              return <div className={`tli ${r.id === next ? 'next' : ''}`} key={r.id}>
                <div className="when">{formatTime(r.due_at)}<small>{dayKey(new Date(r.due_at)) === today ? 'Today' : formatDay(r.due_at)}</small></div>
                <div className="node"><i /></div>
                <div className="rc">
                  <div><span className={done ? 'done' : ''}>{r.title}</span><span className={`pri ${soon ? 'md' : 'lo'}`} style={{ padding: '1px 9px', whiteSpace: 'nowrap' }}>{status}</span></div>
                  <small>{title(r.category)}</small>
                  {!done && <div className="ctr">{actions.map(([name, icon, fn]) => <button key={name} className={name === 'Cancel' ? 'x' : ''} aria-label={`${name}: ${r.title}`} title={name} onClick={fn}><Icon name={icon} size={13} />{r.id === next && name}</button>)}</div>}
                </div>
              </div>;
            })}
          </div>
          {!timeline.length && <Empty>{loading ? 'Loading…' : 'No upcoming reminders.'}</Empty>}
        </Box>
        <div className="col">
          <Box title="CATEGORIES">
            {CATEGORIES.map(([c, color]) => <button key={c} className="cat link" style={{ width: '100%' }} aria-pressed={filter === c} onClick={() => setFilter(f => f === c ? '' : c)}><i style={{ background: color }} /><span>{title(c)}{filter === c ? ' (filtering)' : ''}</span><small>{scheduled.filter(r => r.category === c).length}</small></button>)}
          </Box>
          <Box title="RECURRING">
            {recurring.map(r => <div className="rec" key={r.id}><span className="chip"><Icon name="loop" size={15} /></span><div>{r.title}<small>{title(frequency(r.recurrence_rule).toLowerCase())} · next {formatDay(r.due_at)}, {formatTime(r.due_at)}</small></div></div>)}
            {!recurring.length && <Empty>No repeating reminders.</Empty>}
          </Box>
          <Box className="quiet">
            <div className="legend" style={{ alignItems: 'center' }}><h2>QUIET HOURS</h2>
              <button className="sw" role="switch" aria-label="Quiet hours" aria-checked={!!settings?.quiet_hours_enabled} style={{ opacity: settings?.quiet_hours_enabled ? 1 : .45 }}
                onClick={() => settings?.quiet_hours_start ? void run(() => api.patch('/api/reminders/settings', { quiet_hours_enabled: !settings.quiet_hours_enabled })) : quiet()} /></div>
            <button className="link" onClick={quiet}><p>{settings?.quiet_hours_start?.slice(0, 5) || '22:00'} – {settings?.quiet_hours_end?.slice(0, 5) || '07:00'}</p></button>
            <small>{settings?.quiet_hours_enabled ? 'No notifications' : 'Off'} · {settings?.timezone}</small>
          </Box>
        </div>
        <form className="box form" onSubmit={save}>
          <h2>CREATE REMINDER</h2>
          <div><label htmlFor="t">Reminder title</label><input id="t" type="text" required placeholder="What should I remind you about?" value={draft.title} onChange={set('title')} /></div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <div><label htmlFor="d">Date</label><input id="d" type="date" required min={localDateInput()} value={draft.date} onChange={set('date')} /></div>
            <div><label htmlFor="h">Time</label><input id="h" type="time" required value={draft.time} onChange={set('time')} /></div>
          </div>
          <fieldset><legend>Recurrence</legend>{segment('recurrence', RECURRENCE)}</fieldset>
          <fieldset><legend>Notification channel</legend>{segment('channel', CHANNELS)}</fieldset>
          <div><label htmlFor="c">Category</label><select id="c" value={draft.category} onChange={set('category')}>{CATEGORIES.map(([c]) => <option key={c} value={c}>{title(c)}</option>)}</select></div>
          <div><label htmlFor="z">Timezone</label><select id="z" value={zone} onChange={set('timezone')}>{[...new Set([zone, ...ZONES])].map(z => <option key={z}>{z}</option>)}</select></div>
          <button className="create">Save Reminder</button>
          <p className="say"><Icon name="mic" size={13} />Or say “Remind me tomorrow at 9”</p>
        </form>
      </div>
    </main>
    {form && <FormDialog spec={form} onClose={() => setForm(null)} />}
  </Shell>;
}
