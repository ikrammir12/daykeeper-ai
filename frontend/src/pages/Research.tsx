import { FormEvent, useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { useSearchParams } from 'react-router-dom';
import Shell from '../components/Shell';
import { Bar, Box, Empty, FormDialog, FormSpec, Icon } from '../components/ui';
import { api, formatDay } from '../lib/api';
import { useAction, useData } from '../lib/data';
import { useToast } from '../lib/toast';
import type { Job } from '../lib/types';

type Source = { id: number; citation_label: string; source_type: string; title: string; authors?: string[]; publication_date?: string | null; source_url: string; peer_reviewed?: boolean | null; passage?: string };
type Detail = Job & { report_markdown?: string | null; methodology?: string | null; approval_request_id?: number | null; approval_status?: string | null; sources?: Source[]; saved_note_id?: number | null; indexed_in_knowledge_base?: boolean };

const STAGES: [string, string][] = [['planning', 'Planning research'], ['web', 'Searching web sources'], ['academic', 'Searching academic papers'], ['extracting', 'Extracting evidence'], ['analyzing', 'Analyzing findings'], ['citations', 'Reviewing citations'], ['report', 'Generating report']];
const finished = (j: Job) => ['awaiting_approval', 'approved', 'rejected'].includes(j.status);
const progress = (j: Job) => finished(j) ? 100 : Math.round(100 * Math.max(0, STAGES.findIndex(s => s[0] === j.stage)) / STAGES.length);
const BADGE: Record<string, [string, string]> = { awaiting_approval: ['drf', 'Draft · needs approval'], approved: ['apr', '✓ Approved'], rejected: ['drf', 'Rejected'], failed: ['drf', 'Failed'], running: ['run', 'Running'] };
const domain = (url: string) => { try { return new URL(url).hostname.replace(/^www\./, ''); } catch { return url; } };
const safeUrl = (url: string) => /^https?:\/\//i.test(url) ? url : undefined;

export default function Research() {
  const toast = useToast();
  const [params] = useSearchParams();
  const { data, loading, error, reload } = useData<any>({ research: '/api/research/jobs?limit=30' });
  const run = useAction(reload);
  const [query, setQuery] = useState('');
  const [options, setOptions] = useState({ web: true, academic: true, approval: true, max: 8 });
  const [running, setRunning] = useState(false);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [form, setForm] = useState<FormSpec | null>(null);
  const opened = useRef(false);

  const jobs: Job[] = data.research?.jobs || [];
  const open = (id: number) => api.get<Detail>(`/api/research/jobs/${id}`).then(setDetail).catch(err => toast(err.message, 'error'));

  useEffect(() => {
    if (opened.current || !jobs.length) return;
    opened.current = true;
    void open(Number(params.get('job')) || jobs[0].id);
  }, [jobs.length]);
  // Poll while a job is running so each stage shows as the server reaches it.
  const busy = running || jobs.some(j => j.status === 'running');
  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(() => void reload(), 2000);
    return () => window.clearInterval(timer);
  }, [busy, reload]);

  async function start(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 10) { toast('Ask a question of at least 10 characters.', 'info'); return; }
    setRunning(true); setDetail(null);
    await run(async () => {
      setDetail(await api.post<Detail>('/api/research/jobs', { query, include_web: options.web, include_academic: options.academic, require_approval: options.approval, max_sources: options.max }));
      setQuery('');
    }, 'Research finished');
    setRunning(false);
  }

  const active = (running && jobs.find(j => j.status === 'running')) || jobs.find(j => j.id === detail?.id) || jobs[0];
  const at = !active ? (running ? 0 : -1) : finished(active) && !(running && !detail) ? STAGES.length : STAGES.findIndex(s => s[0] === active.stage);
  const sources = detail?.sources || [];
  const web = sources.filter(s => s.source_type === 'web').length;
  const awaiting = detail?.status === 'awaiting_approval';

  async function decide(decision: 'approve' | 'reject' | 'edit_requested', note: string) {
    if (!detail) return false;
    const ok = await run(async () => {
      if (detail.approval_request_id) await api.post(`/api/approvals/${detail.approval_request_id}/decision`, { decision, note });
      else await api.post(`/api/research/jobs/${detail.id}/approval`, { approved: decision === 'approve' });
    }, decision === 'approve' ? 'Report approved' : decision === 'reject' ? 'Report rejected' : 'Change request recorded');
    await open(detail.id);
    return ok;
  }

  return <Shell title="Research Center">
    <main className="prod kb">
      <div className="ph"><div><h1>Research Center</h1><p className="sub">Discover, investigate and turn information into knowledge.</p></div></div>
      {error && <p className="err">{error}</p>}
      <form className="sr" onSubmit={start}><Icon name="search" /><input type="text" aria-label="Research question" maxLength={2000} placeholder="What would you like Daykeeper to research?" value={query} onChange={e => setQuery(e.target.value)} /><button disabled={running || (!options.web && !options.academic)}>{running ? 'Researching…' : 'Start Research'}</button></form>
      <div className="row-btns" style={{ justifyContent: 'flex-start', fontSize: 12 }}>
        {([['web', 'Web'], ['academic', 'Academic'], ['approval', 'Require my approval']] as const).map(([key, label]) => <label key={key}><input type="checkbox" checked={options[key]} onChange={e => setOptions(o => ({ ...o, [key]: e.target.checked }))} /> {label}</label>)}
        <label>Sources <select className="inp" style={{ minHeight: 26, padding: 2 }} value={options.max} onChange={e => setOptions(o => ({ ...o, max: Number(e.target.value) }))}>{[3, 5, 8, 12, 15].map(n => <option key={n}>{n}</option>)}</select></label>
      </div>
      <section className="box" style={{ padding: 0 }} aria-label="Research progress">
        <ol className="steps">{STAGES.map(([key, label], i) => <li key={key} className={i < at ? 'd' : i === at ? 'c' : ''}><i>{i < at ? '✓' : i + 1}</i>{label}</li>)}</ol>
      </section>
      <div className="rz">
        <div className="col" style={{ gap: 11 }}>
          <Box title="RESEARCH JOBS">
            <div className="scroll">{jobs.map(j => <button className={`job ${detail?.id === j.id ? 'on' : ''}`} style={{ display: 'block', width: '100%' }} key={j.id} onClick={() => void open(j.id)}>
              <div><strong>{j.query}</strong><span className={`tag ${(BADGE[j.status] || BADGE.running)[0]}`}>{(BADGE[j.status] || [null, j.status])[1]}</span></div>
              <Bar value={progress(j)} />
              <div><small>Created {formatDay(j.created_at)}</small><small>{progress(j)}% · {j.source_count ?? 0} sources</small></div>
            </button>)}</div>
            {!jobs.length && <Empty>{loading ? 'Loading…' : 'No research yet. Ask your first question above.'}</Empty>}
          </Box>
          <Box title="EVIDENCE AND SOURCES">
            <div className="scroll">{sources.map(s => <div className="src" key={s.id}>
              <div><strong>[{s.citation_label}] <a href={safeUrl(s.source_url)} target="_blank" rel="noreferrer">{s.title}</a></strong><span className="tag run">{s.source_type === 'web' ? 'Web' : s.peer_reviewed ? 'Peer reviewed' : 'Academic'}</span></div>
              <div><small>{s.authors?.join(', ') || 'Author not listed'} · {s.publication_date || 'Date not available'}</small><small className="ref">{domain(s.source_url)}</small></div>
              {s.passage && <details><summary><small>Evidence passage</small></summary><small>{s.passage}</small></details>}
            </div>)}</div>
            {!sources.length && <Empty>Collected sources appear here.</Empty>}
          </Box>
        </div>
        <section className="box rep" style={detail?.status === 'approved' ? { borderColor: 'rgba(110,231,183,.6)' } : undefined}>
          <div className="legend" style={{ alignItems: 'center' }}><h2>REPORT PREVIEW</h2>{detail && <span className={`tag ${(BADGE[detail.status] || BADGE.running)[0]}`}>{awaiting ? 'DRAFT · AWAITING YOUR APPROVAL' : detail.status.toUpperCase()}</span>}</div>
          {detail ? <>
            <h3>{detail.query}</h3>
            {detail.error && <p className="err">{detail.error}</p>}
            <div className="md">{detail.report_markdown ? <ReactMarkdown>{detail.report_markdown}</ReactMarkdown> : <Empty>This job has no report.</Empty>}
              {sources.length > 0 && <><h2>References</h2><ol>{sources.map(s => <li key={s.id}>[{s.citation_label}] <a href={safeUrl(s.source_url)} target="_blank" rel="noreferrer">{s.title}</a></li>)}</ol></>}</div>
          </> : <Empty>{running ? 'Working through your question. Keep this page open.' : 'Select a research job to read its report.'}</Empty>}
          {awaiting && <div className="gate">
            <small>{detail.approval_status === 'edit_requested' ? 'Changes requested. Approve or reject when ready.' : 'Nothing is saved until you approve'}</small>
            <button onClick={() => setForm({ title: 'Request changes', submit: 'Send request', fields: [{ name: 'note', label: 'What should change?', type: 'textarea', required: true }], onSubmit: v => decide('edit_requested', v.note) })}>Request changes</button>
            <button onClick={() => void decide('reject', 'Rejected from Research Center.')}>Reject</button>
            <button className="ok" onClick={() => void decide('approve', 'Approved from Research Center.')}>Approve report</button>
          </div>}
          {detail?.status === 'approved' && detail.saved_note_id && <div className="gate"><small>Saved to your notes{detail.indexed_in_knowledge_base ? ' and indexed' : '. Indexing is pending'}</small>
            {!detail.indexed_in_knowledge_base && <button onClick={() => void run(() => api.post(`/api/research/jobs/${detail.id}/index`, {}), 'Indexed').then(() => open(detail.id))}>Retry indexing</button>}</div>}
        </section>
      </div>
    </main>
    <aside aria-label="Research insights">
      <h2>RESEARCH ACTIVITY</h2>
      <ul>{jobs.slice(0, 3).map(j => <li key={j.id}><b style={{ background: j.status === 'running' ? '#22D3EE' : '#A78BFA' }} /><div><p>{j.status === 'running' ? STAGES.find(s => s[0] === j.stage)?.[1] || 'Starting' : j.query}</p><small>{j.status === 'running' ? j.query : `${(BADGE[j.status] || [null, j.status])[1]} · ${formatDay(j.created_at)}`}</small></div></li>)}</ul>
      {!jobs.length && <Empty>No activity yet.</Empty>}
      <h2>SOURCE STATISTICS ({sources.length})</h2>
      {sources.length > 0 && <div className="stk" role="img" aria-label={`${web} web, ${sources.length - web} academic`}><i style={{ flex: web, background: '#8B5CF6' }} /><i style={{ flex: sources.length - web, background: '#22D3EE' }} /></div>}
      {([['Web', '#8B5CF6', web], ['Academic', '#22D3EE', sources.length - web], ['Peer reviewed', '#34D399', sources.filter(s => s.peer_reviewed).length]] as const).map(([name, color, n]) => <div className="cat" key={name}><i style={{ background: color }} /><span>{name}</span><small>{n}</small></div>)}
      <h2 style={{ marginTop: 20 }}>RECENT REPORTS</h2>
      <ul>{jobs.filter(finished).slice(0, 3).map(j => <li key={j.id}><b style={{ background: j.status === 'approved' ? '#6EE7B7' : '#FCD34D' }} /><button className="link" onClick={() => void open(j.id)}><p>{j.query}</p><small>{(BADGE[j.status] || [null, j.status])[1]}</small></button></li>)}</ul>
    </aside>
    {form && <FormDialog spec={form} onClose={() => setForm(null)} />}
  </Shell>;
}
