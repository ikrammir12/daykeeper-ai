import { CSSProperties, ReactNode, useEffect, useRef, useState } from 'react';
import { NavLink, Link } from 'react-router-dom';
import { api, formatDate, setFormatPrefs } from '../lib/api';
import { readVoiceSettings } from '../lib/voice';
import { Icon, IconName } from './ui';

export type Note = { id: number; title: string; message: string; category: string; is_read: boolean; created_at: string; related_type?: string };
export type Prefs = { display_name: string; workspace_name: string; interaction_mode: 'voice' | 'text'; memory_enabled: boolean; knowledge_source: string; default_language: string; date_format: 'medium' | 'us' | 'iso'; time_format: '12h' | '24h' };

const NAV: [string, string, IconName][] = [
  ['/', 'Overview', 'overview'], ['/assistant', 'Voice Assistant', 'voice'], ['/productivity', 'Productivity', 'bolt'],
  ['/reminders', 'Reminders', 'bell'], ['/knowledge', 'Knowledge Base', 'book'], ['/research', 'Research Center', 'search'],
  ['/approvals', 'Approvals', 'shield'], ['/settings', 'Settings', 'gear'],
];
const spoken = new Set<number>();
const startedAt = Date.now();

export default function Shell({ title, children, state, className = '', style }: { title: string; children: ReactNode; state?: string; className?: string; style?: CSSProperties }) {
  const [online, setOnline] = useState<boolean | null>(null);
  const [prefs, setPrefs] = useState<Prefs | null>(null);
  const [notes, setNotes] = useState<Note[]>([]);
  const [open, setOpen] = useState(false);
  const alive = useRef(true);

  async function loadNotes() {
    try {
      const result = await api.get<{ notifications: Note[] }>('/api/notifications?limit=12');
      if (!alive.current) return;
      setNotes(result.notifications || []);
      // Voice-channel reminders are read aloud once, when they arrive.
      for (const item of result.notifications || []) {
        if (item.related_type !== 'voice_reminder' || item.is_read || spoken.has(item.id) || Date.parse(item.created_at) < startedAt - 60_000) continue;
        spoken.add(item.id);
        const say = new SpeechSynthesisUtterance(`Reminder. ${item.title}`);
        say.volume = readVoiceSettings().volume;
        window.speechSynthesis?.speak(say);
      }
    } catch { /* The page shows connection problems. */ }
  }
  useEffect(() => {
    alive.current = true;
    const tick = () => {
      api.get('/health', false).then(() => alive.current && setOnline(true)).catch(() => alive.current && setOnline(false));
      void loadNotes();
    };
    tick();
    api.get<Prefs>('/api/preferences').then(value => { if (alive.current) { setFormatPrefs(value); setPrefs(value); } }).catch(() => undefined);
    const timer = window.setInterval(tick, 15000);
    return () => { alive.current = false; window.clearInterval(timer); };
  }, []);

  const unread = notes.filter(n => !n.is_read).length;
  const initials = (prefs?.display_name || 'DK').split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase();
  return <div className={`app ${className}`} data-state={state} style={style}>
    <nav aria-label="Main">
      <div className="logo"><i />Daykeeper</div>
      {NAV.map(([to, label, icon]) => <NavLink key={to} to={to} end={to === '/'}><Icon name={icon} /><span>{label}</span></NavLink>)}
    </nav>
    <header>
      <div><strong>{prefs?.workspace_name || 'My Workspace'}</strong> <span className="muted">/ {title}</span></div>
      <div className="me">
        <span className="muted">{new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }).format(new Date())}</span>
        <div className="pop">
          <button className="bell" aria-label={`Notifications, ${unread} unread`} aria-expanded={open} onClick={() => setOpen(v => !v)}><Icon name="bell" size={16} />{unread > 0 && <b>{unread}</b>}</button>
          {open && <div className="menu">
            <div className="legend"><h2>NOTIFICATIONS</h2><button className="btn" onClick={() => void api.post('/api/notifications/read-all', {}).then(loadNotes)}>Mark all read</button></div>
            {notes.map(n => <button key={n.id} className="link cat" style={{ width: '100%', height: 'auto', padding: '7px 0' }} onClick={() => void api.post(`/api/notifications/${n.id}/read`, {}).then(loadNotes)}>
              <i style={{ background: n.is_read ? '#4B5274' : '#22D3EE' }} /><span>{n.title}<br /><small>{n.message} · {formatDate(n.created_at)}</small></span>
            </button>)}
            {!notes.length && <p className="empty">No notifications yet.</p>}
          </div>}
        </div>
        <Link className="av" to="/settings" aria-label="Profile and settings">{initials}</Link>
      </div>
    </header>
    {children}
    <footer>
      <span><i style={{ background: online ? '#34D399' : '#FB7185' }} />{online === null ? 'CONNECTING' : online ? 'CONNECTED' : 'API OFFLINE'}</span>
      <span><i />Powered by LangGraph</span><span><i style={{ background: '#22D3EE' }} />Groq Whisper</span>
      <span><i style={{ background: '#A78BFA' }} />Personal Memory {prefs?.memory_enabled === false ? 'Off' : 'Active'}</span>
    </footer>
  </div>;
}
