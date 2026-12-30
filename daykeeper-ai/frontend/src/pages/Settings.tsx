import { FormEvent, useEffect, useState } from 'react';
import { Bell, Database, Shield, SlidersHorizontal } from 'lucide-react';
import { api, getOwnerId, setOwnerId } from '../lib/api';
import { Button, FieldRow, Input, InlineError, Loading, PageHeader, Panel, Select } from '../components/ui';
import { useToast } from '../lib/toast';

type Preferences = { notifications_enabled: boolean; in_app_enabled: boolean; reminders_enabled: boolean; research_enabled: boolean; approvals_enabled: boolean };
type ReminderSettings = { timezone: string; default_channel: string; quiet_hours_enabled: boolean; quiet_hours_start?: string | null; quiet_hours_end?: string | null };

export default function SettingsPage() {
  const toast = useToast();
  const [owner, setOwner] = useState(String(getOwnerId()));
  const [preferences, setPreferences] = useState<Preferences>({ notifications_enabled: true, in_app_enabled: true, reminders_enabled: true, research_enabled: true, approvals_enabled: true });
  const [reminder, setReminder] = useState<ReminderSettings>({ timezone: 'Asia/Karachi', default_channel: 'desktop', quiet_hours_enabled: false, quiet_hours_start: '22:00', quiet_hours_end: '07:00' });
  const [health, setHealth] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  useEffect(() => { void load(); }, []);
  async function load() {
    setLoading(true); setError('');
    const results = await Promise.allSettled([api.get<Preferences>('/api/notifications/preferences'), api.get<ReminderSettings>('/api/reminders/settings'), api.get<any>('/health', false)]);
    if (results[0].status === 'fulfilled') setPreferences(results[0].value);
    if (results[1].status === 'fulfilled') setReminder({ ...results[1].value, quiet_hours_start: results[1].value.quiet_hours_start?.slice(0, 5) || null, quiet_hours_end: results[1].value.quiet_hours_end?.slice(0, 5) || null });
    if (results[2].status === 'fulfilled') setHealth(results[2].value);
    if (results.every(x => x.status === 'rejected')) setError('Could not load settings from Daykeeper.');
    setLoading(false);
  }
  async function savePreferences(e: FormEvent) { e.preventDefault(); try { const value = await api.patch<Preferences>('/api/notifications/preferences', preferences); setPreferences(value); toast('Notification preferences saved.', 'success'); } catch (err) { toast(err instanceof Error ? err.message : 'Could not save preferences.', 'error'); } }
  async function saveReminder(e: FormEvent) { e.preventDefault(); try { const value = await api.patch<ReminderSettings>('/api/reminders/settings', reminder); setReminder(value); toast('Reminder settings saved.', 'success'); } catch (err) { toast(err instanceof Error ? err.message : 'Could not save reminder settings.', 'error'); } }
  function saveOwner(e: FormEvent) { e.preventDefault(); try { setOwnerId(Number(owner)); toast('Owner ID changed. Reloading your dashboard data.', 'success'); window.setTimeout(() => window.location.reload(), 450); } catch (err) { toast(err instanceof Error ? err.message : 'Invalid owner ID.', 'error'); } }

  return <>
    <PageHeader title="Settings" description="Control your local workspace, reminder timezone and notification preferences." />
    {error && <InlineError message={error}/>}
    {loading ? <Loading/> : <div className="settings-grid">
      <Panel title="Local workspace identity" subtitle="Development-only owner selector"><form className="form-stack" onSubmit={saveOwner}><Input label="Daykeeper owner ID" type="number" min="1" value={owner} onChange={e => setOwner(e.target.value)} required/><Button type="submit">Save owner ID</Button></form><div className="security-callout"><Shield size={17}/><p>This backend currently uses owner_id query parameters and does not have authenticated user sessions. Keep it on your own machine or trusted local network. Do not expose it publicly.</p></div></Panel>
      <Panel title="Notification preferences" subtitle="Choose which in-app updates Daykeeper may create"><form className="form-stack" onSubmit={savePreferences}>{([['notifications_enabled','All notifications'],['in_app_enabled','In-app notifications'],['reminders_enabled','Reminder notifications'],['research_enabled','Research updates'],['approvals_enabled','Approval requests']] as [keyof Preferences,string][]).map(([key,label]) => <label className="preference-row" key={key}><span><strong>{label}</strong><small>{key === 'notifications_enabled' ? 'Master notification switch' : `Control ${label.toLowerCase()}`}</small></span><input type="checkbox" checked={preferences[key]} onChange={e => setPreferences(v => ({ ...v, [key]: e.target.checked }))}/></label>)}<Button type="submit"><Bell size={16}/> Save preferences</Button></form></Panel>
      <Panel title="Reminder defaults" subtitle="These values are used when reminders do not specify their own settings"><form className="form-stack" onSubmit={saveReminder}><FieldRow><Select label="Timezone" value={reminder.timezone} onChange={e => setReminder(v => ({ ...v, timezone: e.target.value }))}><option value="Asia/Karachi">Asia/Karachi</option><option value="UTC">UTC</option><option value="Asia/Dubai">Asia/Dubai</option><option value="Europe/London">Europe/London</option></Select><Select label="Default channel" value={reminder.default_channel} onChange={e => setReminder(v => ({ ...v, default_channel: e.target.value }))}><option value="desktop">Desktop</option><option value="in_app">In-app</option><option value="console">Console</option></Select></FieldRow><label className="preference-row"><span><strong>Quiet hours</strong><small>Defer notifications during selected hours</small></span><input type="checkbox" checked={reminder.quiet_hours_enabled} onChange={e => setReminder(v => ({ ...v, quiet_hours_enabled: e.target.checked }))}/></label><FieldRow><Input label="Quiet hours start" type="time" value={reminder.quiet_hours_start || ''} onChange={e => setReminder(v => ({ ...v, quiet_hours_start: e.target.value }))}/><Input label="Quiet hours end" type="time" value={reminder.quiet_hours_end || ''} onChange={e => setReminder(v => ({ ...v, quiet_hours_end: e.target.value }))}/></FieldRow><Button type="submit"><SlidersHorizontal size={16}/> Save reminder defaults</Button></form></Panel>
      <Panel title="System status" subtitle="Live response from the backend health endpoint"><div className="health-status"><div className={`health-circle ${health?.status === 'healthy' ? 'healthy' : 'unhealthy'}`}><Database size={22}/></div><div><strong>{health?.application || 'Daykeeper API'}</strong><span>{health?.status === 'healthy' ? 'Healthy and responding' : 'Not reachable'}</span></div></div><p className="field-note">The health endpoint checks the API process only. Database, Groq, ChromaDB and external services need separate runtime checks.</p></Panel>
    </div>}
  </>;
}
