import { ReactNode, useEffect, useState } from 'react';
import Shell from '../components/Shell';
import { Box, Empty, Modal } from '../components/ui';
import { api, formatDay, getOwnerId, setFormatPrefs, setOwnerId } from '../lib/api';
import { useToast } from '../lib/toast';
import { readVoiceSettings, saveVoiceSettings, VoiceSettings } from '../lib/voice';

const SECTIONS = [['profile', 'Profile'], ['ai', 'AI Preferences'], ['voice', 'Voice'], ['notifications', 'Notifications'], ['regional', 'Regional'], ['privacy', 'Privacy'], ['connections', 'Connections']];
const PREF_KEYS = ['display_name', 'workspace_name', 'interaction_mode', 'response_style', 'personalize', 'memory_enabled', 'knowledge_source', 'default_language', 'date_format', 'time_format', 'mcp_permissions'];
const ZONES = ['Asia/Karachi', 'UTC', 'Asia/Dubai', 'Europe/London', 'America/New_York'];

export default function Settings() {
  const toast = useToast();
  const [prefs, setPrefs] = useState<any>(null);
  const [alerts, setAlerts] = useState<any>(null);
  const [reminder, setReminder] = useState<any>(null);
  const [voice, setVoice] = useState<VoiceSettings>(readVoiceSettings());
  const [services, setServices] = useState<{ name: string; detail: string; ok: boolean }[]>([]);
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const [dialog, setDialog] = useState<'memory' | 'mcp' | ''>('');
  const [memories, setMemories] = useState<any[]>([]);
  const [tools, setTools] = useState<Record<string, string[]>>({});
  const [dirty, setDirty] = useState(false);
  const [error, setError] = useState('');

  async function load() {
    setError('');
    try {
      const [p, n, r] = await Promise.all([api.get<any>('/api/preferences'), api.get<any>('/api/notifications/preferences'), api.get<any>('/api/reminders/settings')]);
      setPrefs(p); setAlerts(n); setReminder({ ...r, quiet_hours_start: r.quiet_hours_start?.slice(0, 5) || '22:00', quiet_hours_end: r.quiet_hours_end?.slice(0, 5) || '07:00' });
      setVoice(readVoiceSettings()); setDirty(false);
    } catch (err) { setError(err instanceof Error ? err.message : 'Settings could not be loaded.'); }
    api.get<any>('/api/system/status').then(v => setServices(v.services)).catch(() => setServices([]));
    navigator.mediaDevices?.enumerateDevices().then(list => setMics(list.filter(d => d.kind === 'audioinput' && d.deviceId))).catch(() => undefined);
  }
  useEffect(() => { void load(); }, []);

  async function save() {
    try {
      const body = Object.fromEntries(PREF_KEYS.map(k => [k, prefs[k]]));
      const { owner_id: _a, ...alertBody } = alerts;
      const { timezone, default_channel, quiet_hours_enabled, quiet_hours_start, quiet_hours_end } = reminder;
      await api.patch('/api/preferences', body);
      await api.patch('/api/notifications/preferences', alertBody);
      await api.patch('/api/reminders/settings', { timezone, default_channel, quiet_hours_enabled, quiet_hours_start, quiet_hours_end });
      saveVoiceSettings(voice); setFormatPrefs(prefs); setDirty(false);
      toast('Changes saved', 'success');
      window.setTimeout(() => window.location.reload(), 500);
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not save.', 'error'); }
  }
  const change = <T,>(setter: (fn: (v: T) => T) => void, patch: Partial<T>) => { setter(v => ({ ...v, ...patch })); setDirty(true); };

  const row = (label: string, control: ReactNode) => <label className="f"><span>{label}</span>{control}</label>;
  const select = (label: string, value: string, options: [string, string][], onChange: (v: string) => void) => row(label, <select value={value} onChange={e => onChange(e.target.value)}>{options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>);
  const toggle = (label: string, checked: boolean, onChange?: (v: boolean) => void) => row(label, <input type="checkbox" role="switch" checked={checked} disabled={!onChange} onChange={e => onChange?.(e.target.checked)} />);
  const segment = (label: string, value: string, options: [string, string][], onChange: (v: string) => void) => <div className="f"><span>{label}</span><div className="sm" role="radiogroup" aria-label={label}>{options.map(([v, l]) => <label key={v}><input type="radio" name={label} checked={value === v} onChange={() => onChange(v)} /><span>{l}</span></label>)}</div></div>;
  const button = (label: string, text: string, onClick: () => void) => <div className="f"><span>{label}</span><button type="button" className="mini" onClick={onClick}>{text}</button></div>;

  const pref = (patch: any) => change(setPrefs, patch);
  const sound = (patch: Partial<VoiceSettings>) => change(setVoice, patch);
  const alert = (patch: any) => change(setAlerts, patch);
  const rem = (patch: any) => change(setReminder, patch);

  async function openMemory() { setDialog('memory'); setMemories((await api.get<any>('/api/memories')).memories || []); }
  async function openMcp() {
    setDialog('mcp');
    for (const w of ['memory', 'productivity', 'reminder', 'research']) {
      api.get<any>(`/api/mcp/tools?workflow=${w}`).then(r => setTools(t => ({ ...t, [w]: r.tools.map((x: any) => x.name) }))).catch(() => setTools(t => ({ ...t, [w]: ['Unavailable'] })));
    }
  }

  return <Shell title="Settings">
    <main className="prod">
      <div className="ph">
        <div><h1>Settings</h1><p className="sub">Customize your personal AI workspace.</p></div>
        <div className="acts"><button className="goal" disabled={!dirty} onClick={() => void load()}>Discard</button><button className="create" disabled={!dirty} onClick={() => void save()}>Save Changes</button></div>
      </div>
      {error && <p className="err">{error}</p>}
      {!prefs || !alerts || !reminder ? <Empty>{error ? 'Check the API and database, then reload.' : 'Loading…'}</Empty> : <div className="sg">
        <div className="sn" aria-label="Settings sections">{SECTIONS.map(([id, name]) => <a key={id} href={`#${id}`}>{name}</a>)}</div>
        <div className="col" style={{ gap: 11 }}>
          <section className="box" id="profile"><h2>PROFILE</h2>
            <div className="who"><div className="av">{prefs.display_name?.slice(0, 2).toUpperCase()}</div><div>{prefs.display_name}<br /><small>{prefs.email}</small></div></div>
            {row('Display name', <input type="text" maxLength={100} value={prefs.display_name} onChange={e => pref({ display_name: e.target.value })} />)}
            {row('Workspace name', <input type="text" maxLength={80} value={prefs.workspace_name} onChange={e => pref({ workspace_name: e.target.value })} />)}
            {row('Member since', <span>{formatDay(prefs.member_since)}</span>)}
            {button(`Account ID ${getOwnerId()}`, 'Switch', () => {
              const value = window.prompt('Local account ID', String(getOwnerId()));
              if (!value) return;
              try { setOwnerId(Number(value)); window.location.reload(); } catch (err) { toast((err as Error).message, 'error'); }
            })}
            <small>Local use only: this app has no sign-in, so don’t expose it publicly.</small>
          </section>
          <section className="box" id="regional"><h2>REGIONAL PREFERENCES</h2>
            {select('Timezone', reminder.timezone, [...new Set([reminder.timezone, ...ZONES])].map(z => [z, z]), v => rem({ timezone: v }))}
            {select('Date format', prefs.date_format, [['medium', '28 Dec'], ['us', '12/28/2026'], ['iso', '2026-12-28']], v => pref({ date_format: v }))}
            {select('Time format', prefs.time_format, [['12h', '12-hour'], ['24h', '24-hour']], v => pref({ time_format: v }))}
            {select('Default language', prefs.default_language, [['en', 'English'], ['ur', 'Urdu']], v => pref({ default_language: v }))}
          </section>
        </div>
        <div className="col" style={{ gap: 11 }}>
          <section className="box" id="ai"><h2>AI PREFERENCES</h2>
            {segment('Interaction mode', prefs.interaction_mode, [['voice', 'Voice'], ['text', 'Text']], v => pref({ interaction_mode: v }))}
            {segment('Response style', prefs.response_style, [['concise', 'Concise'], ['balanced', 'Balanced'], ['detailed', 'Detailed']], v => pref({ response_style: v }))}
            {toggle('Personalize responses', prefs.personalize, v => pref({ personalize: v }))}
            {toggle('Save new memories', prefs.memory_enabled, v => pref({ memory_enabled: v }))}
          </section>
          <section className="box" id="voice"><h2>VOICE SETTINGS</h2>
            {select('Microphone', voice.deviceId, [['', 'System default'], ...mics.map((m, i) => [m.deviceId, m.label || `Microphone ${i + 1}`] as [string, string])], v => sound({ deviceId: v }))}
            {select('Speech language', voice.language, [['en', 'English'], ['ur', 'Urdu']], v => sound({ language: v }))}
            {toggle('Play voice responses', voice.playback, v => sound({ playback: v }))}
            {toggle('Noise suppression', voice.noiseSuppression, v => sound({ noiseSuppression: v }))}
            {row('Playback volume', <input type="range" min={0} max={1} step={0.1} value={voice.volume} onChange={e => sound({ volume: Number(e.target.value) })} />)}
          </section>
        </div>
        <div className="col" style={{ gap: 11 }}>
          <section className="box" id="notifications"><h2>NOTIFICATIONS</h2>
            {toggle('All notifications', alerts.notifications_enabled, v => alert({ notifications_enabled: v }))}
            {toggle('In-app notifications', alerts.in_app_enabled, v => alert({ in_app_enabled: v }))}
            {toggle('Reminder notifications', alerts.reminders_enabled, v => alert({ reminders_enabled: v }))}
            {toggle('Research updates', alerts.research_enabled, v => alert({ research_enabled: v }))}
            {toggle('Approval alerts', alerts.approvals_enabled, v => alert({ approvals_enabled: v }))}
            {select('Default channel', reminder.default_channel, [['in_app', 'In-app'], ['voice', 'Voice'], ['email', 'Email'], ['desktop', 'Desktop'], ['console', 'Console']], v => rem({ default_channel: v }))}
            {toggle('Quiet hours', reminder.quiet_hours_enabled, v => rem({ quiet_hours_enabled: v }))}
            {row('Quiet from', <input type="time" value={reminder.quiet_hours_start} onChange={e => rem({ quiet_hours_start: e.target.value })} />)}
            {row('Until', <input type="time" value={reminder.quiet_hours_end} onChange={e => rem({ quiet_hours_end: e.target.value })} />)}
          </section>
          <section className="box" id="privacy"><h2>PRIVACY AND PERMISSIONS</h2>
            {select('Knowledge sources', prefs.knowledge_source, [['all', 'All saved sources'], ['document', 'Documents only'], ['note', 'Notes only'], ['conversation', 'Conversations only']], v => pref({ knowledge_source: v }))}
            {button('Memory management', 'Review memory', () => void openMemory())}
            {button('MCP permissions', 'Manage', () => void openMcp())}
            {toggle('Approve before deleting documents', true)}
            {toggle('Approve before bulk rescheduling', true)}
            <small>These approvals are always required.</small>
          </section>
        </div>
      </div>}
      <section className="box" id="connections"><h2>SYSTEM CONNECTIONS</h2>
        <div className="conn">{services.map(s => <div key={s.name}><i style={s.ok ? undefined : { background: '#FB7185', boxShadow: 'none' }} /><span>{s.name}<small style={s.ok ? undefined : { color: '#FDA4AF' }}>{s.ok ? 'Connected' : 'Unavailable'} · {s.detail}</small></span></div>)}</div>
        {!services.length && <Empty>Status could not be read.</Empty>}
      </section>
    </main>
    {dialog === 'memory' && <Modal title="Saved memories" onClose={() => setDialog('')}>
      {memories.map(m => <div className="cat" style={{ height: 'auto', padding: '6px 0' }} key={m.id}><span>{m.title}<br /><small>{m.content}</small></span><button className="btn no" onClick={() => { if (window.confirm(`Forget "${m.title}"?`)) void api.delete(`/api/memories/${m.id}`).then(openMemory).catch(e => toast(e.message, 'error')); }}>Forget</button></div>)}
      {!memories.length && <Empty>No saved memories.</Empty>}
    </Modal>}
    {dialog === 'mcp' && prefs && <Modal title="MCP permissions" onClose={() => setDialog('')}>
      {Object.entries(prefs.mcp_permissions as Record<string, boolean>).map(([w, on]) => <div key={w}>
        {toggle(w[0].toUpperCase() + w.slice(1), on, v => pref({ mcp_permissions: { ...prefs.mcp_permissions, [w]: v } }))}
        <small>{tools[w]?.join(', ') || 'Checking tools…'}</small>
      </div>)}
      <p>Close this window, then select Save Changes.</p>
    </Modal>}
  </Shell>;
}
