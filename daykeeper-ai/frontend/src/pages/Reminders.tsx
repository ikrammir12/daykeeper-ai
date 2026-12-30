import { FormEvent, useEffect, useState } from 'react';
import { Bell, CalendarClock, Clock3, PauseCircle, Plus, Repeat2, Settings2, XCircle } from 'lucide-react';
import { api, formatDate, isoFromLocal, localDateTimeInput } from '../lib/api';
import { Badge, Button, EmptyState, FieldRow, Input, InlineError, Loading, PageHeader, Panel, Select, Textarea } from '../components/ui';
import { useToast } from '../lib/toast';

type Reminder = { id: number; title: string; message?: string | null; due_at: string; timezone: string; recurrence_rule?: string | null; status: string; channel: string };
type Settings = { timezone: string; default_channel: string; quiet_hours_enabled: boolean; quiet_hours_start?: string | null; quiet_hours_end?: string | null };

export default function RemindersPage() {
  const toast = useToast();
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [settings, setSettings] = useState<Settings>({ timezone: 'Asia/Karachi', default_channel: 'desktop', quiet_hours_enabled: false, quiet_hours_start: '22:00', quiet_hours_end: '07:00' });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [naturalText, setNaturalText] = useState('');
  const [quick, setQuick] = useState({ title: '', due: '', recurrence: 'none', message: '' });
  const [showSettings, setShowSettings] = useState(false);
  const [clarification, setClarification] = useState('');

  async function load() {
    setLoading(true); setError('');
    try {
      const [r, s] = await Promise.all([api.get<any>('/api/reminders'), api.get<Settings>('/api/reminders/settings')]);
      setReminders(r.reminders || []); setSettings({ ...s, quiet_hours_start: s.quiet_hours_start?.slice(0, 5) || null, quiet_hours_end: s.quiet_hours_end?.slice(0, 5) || null });
    } catch (err) { setError(err instanceof Error ? err.message : 'Could not load reminders.'); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, []);

  async function createFromText(e: FormEvent) {
    e.preventDefault(); setClarification('');
    try {
      const result = await api.post<any>('/api/reminders/from-text', { text: naturalText });
      if (result.needs_clarification) { setClarification(result.question || 'Please provide an exact date and time.'); toast('Daykeeper needs a clearer time.', 'info'); }
      else { toast('Reminder scheduled.', 'success'); setNaturalText(''); await load(); }
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not create reminder.', 'error'); }
  }
  async function createQuick(e: FormEvent) {
    e.preventDefault();
    try {
      const frequency = quick.recurrence === 'none' ? null : `FREQ=${quick.recurrence.toUpperCase()};INTERVAL=1`;
      await api.post('/api/reminders', { title: quick.title, message: quick.message || null, due_at: isoFromLocal(quick.due), timezone: settings.timezone || 'Asia/Karachi', recurrence_rule: frequency, channel: settings.default_channel || 'desktop' });
      toast('Reminder created.', 'success'); setQuick({ title: '', due: '', recurrence: 'none', message: '' }); await load();
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not create reminder.', 'error'); }
  }
  async function snooze(id: number, minutes: number) { try { await api.post(`/api/reminders/${id}/snooze`, { minutes }); toast(`Reminder snoozed for ${minutes} minutes.`, 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not snooze reminder.', 'error'); } }
  async function cancel(id: number) { if (!window.confirm('Cancel this reminder?')) return; try { await api.post(`/api/reminders/${id}/cancel`); toast('Reminder cancelled.', 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not cancel reminder.', 'error'); } }
  async function updateDue(item: Reminder) {
    const value = window.prompt('Enter the new date and time (YYYY-MM-DDTHH:mm)', localDateTimeInput(item.due_at));
    if (!value) return;
    try { await api.patch(`/api/reminders/${item.id}`, { due_at: isoFromLocal(value) }); toast('Reminder rescheduled.', 'success'); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Could not reschedule reminder.', 'error'); }
  }
  async function saveSettings(e: FormEvent) {
    e.preventDefault();
    try { const updated = await api.patch<Settings>('/api/reminders/settings', settings); setSettings(updated); toast('Reminder settings saved.', 'success'); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not save settings.', 'error'); }
  }

  const active = reminders.filter(r => r.status === 'scheduled');
  return <>
    <PageHeader title="Reminders" description="Keep important things from slipping through the cracks." action={<Button variant="secondary" onClick={() => setShowSettings(v => !v)}><Settings2 size={16}/> Preferences</Button>} />
    {error && <InlineError message={error}/>}
    {showSettings && <Panel title="Reminder preferences" subtitle="Timezone, delivery channel and quiet hours"><form className="form-stack" onSubmit={saveSettings}><FieldRow><Select label="Timezone" value={settings.timezone} onChange={e => setSettings(v => ({ ...v, timezone: e.target.value }))}><option value="Asia/Karachi">Asia/Karachi</option><option value="UTC">UTC</option><option value="Asia/Dubai">Asia/Dubai</option><option value="Europe/London">Europe/London</option><option value="America/New_York">America/New_York</option></Select><Select label="Default channel" value={settings.default_channel} onChange={e => setSettings(v => ({ ...v, default_channel: e.target.value }))}><option value="desktop">Desktop</option><option value="in_app">In-app</option><option value="console">Console (development)</option></Select></FieldRow><label className="check-field"><input type="checkbox" checked={settings.quiet_hours_enabled} onChange={e => setSettings(v => ({ ...v, quiet_hours_enabled: e.target.checked }))}/> Enable quiet hours</label><FieldRow><Input label="Quiet hours start" type="time" value={settings.quiet_hours_start || ''} onChange={e => setSettings(v => ({ ...v, quiet_hours_start: e.target.value }))}/><Input label="Quiet hours end" type="time" value={settings.quiet_hours_end || ''} onChange={e => setSettings(v => ({ ...v, quiet_hours_end: e.target.value }))}/></FieldRow><Button type="submit">Save preferences</Button></form></Panel>}
    <div className="content-two-column reminders-create-grid"><Panel title="Create with natural language" subtitle="Describe what you need and when"><form className="form-stack" onSubmit={createFromText}><Textarea label="Reminder request" rows={3} placeholder="Remind me to call the dentist tomorrow at 10 AM" value={naturalText} onChange={e => setNaturalText(e.target.value)} required/><Button type="submit" disabled={!naturalText.trim()}><SparkleIcon/> Understand and schedule</Button>{clarification && <div className="clarification-banner">{clarification}</div>}</form></Panel>
      <Panel title="Create a precise reminder" subtitle="Choose an exact date and time"><form className="form-stack" onSubmit={createQuick}><Input label="Title" value={quick.title} onChange={e => setQuick(v => ({ ...v, title: e.target.value }))} placeholder="What should Daykeeper remind you?" required/><Input label="Date and time" type="datetime-local" value={quick.due} onChange={e => setQuick(v => ({ ...v, due: e.target.value }))} required/><Textarea label="Message (optional)" rows={2} value={quick.message} onChange={e => setQuick(v => ({ ...v, message: e.target.value }))}/><FieldRow><Select label="Repeat" value={quick.recurrence} onChange={e => setQuick(v => ({ ...v, recurrence: e.target.value }))}><option value="none">Does not repeat</option><option value="daily">Every day</option><option value="weekly">Every week</option><option value="monthly">Every month</option></Select><Select label="Delivery" value={settings.default_channel} onChange={e => setSettings(v => ({ ...v, default_channel: e.target.value }))}><option value="desktop">Desktop</option><option value="in_app">In-app</option><option value="console">Console</option></Select></FieldRow><Button type="submit" disabled={!quick.title.trim() || !quick.due}><Plus size={16}/> Create reminder</Button></form></Panel></div>
    <Panel title="Your reminders" subtitle={`${active.length} scheduled · ${reminders.length} total`} action={<Button size="sm" variant="ghost" onClick={() => void load()}>Refresh</Button>}>
      {loading ? <Loading/> : reminders.length ? <div className="reminder-grid">{reminders.map(item => <div className="reminder-card" key={item.id}><div className="reminder-top"><span className="list-icon blue-soft"><Bell size={17}/></span><Badge tone={item.status === 'scheduled' ? 'blue' : item.status === 'cancelled' ? 'red' : 'neutral'}>{item.status}</Badge></div><h3>{item.title}</h3>{item.message && <p>{item.message}</p>}<div className="reminder-date"><CalendarClock size={15}/>{formatDate(item.due_at)}</div><div className="reminder-meta"><span>{item.timezone}</span>{item.recurrence_rule && <span><Repeat2 size={13}/> {item.recurrence_rule.replaceAll(';', ' · ')}</span>}</div>{item.status === 'scheduled' && <div className="reminder-actions"><Button size="sm" variant="secondary" onClick={() => void snooze(item.id, 10)}><PauseCircle size={14}/> 10 min</Button><Button size="sm" variant="secondary" onClick={() => void updateDue(item)}>Reschedule</Button><Button size="sm" variant="ghost" onClick={() => void cancel(item.id)}><XCircle size={14}/></Button></div>}</div>)}</div> : <EmptyState icon={<Bell size={22}/>} title="No reminders yet" description="Create a precise reminder or describe it naturally to Daykeeper."/>}
    </Panel>
  </>;
}
function SparkleIcon() { return <Clock3 size={16}/>; }
