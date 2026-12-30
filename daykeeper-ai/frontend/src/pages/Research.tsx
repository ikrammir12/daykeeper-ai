import { FormEvent, useEffect, useState } from 'react';
import { BookOpen, ExternalLink, FileSearch, FlaskConical, RefreshCw, Search, ShieldCheck } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { api, formatDate } from '../lib/api';
import { Badge, Button, EmptyState, Input, InlineError, Loading, PageHeader, Panel, Select, Textarea } from '../components/ui';
import { useToast } from '../lib/toast';

type Job = { id: number; query: string; status: string; created_at?: string; completed_at?: string; saved_note_id?: number | null; indexed_in_knowledge_base?: boolean; error?: string | null };
type Source = { id: number; citation_label: string; source_type: string; title: string; authors?: string[]; publication_date?: string | null; retrieved_at?: string; source_url: string; publisher?: string | null; publication_name?: string | null; publication_type?: string | null; peer_reviewed?: boolean | null; passage?: string };
type ResearchDetail = Job & { report_markdown?: string | null; methodology?: string | null; approval_request_id?: number | null; approval_status?: string | null; research_plan?: any; findings?: any; sources?: Source[]; evidence?: any[] };

export default function ResearchPage() {
  const toast = useToast();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selected, setSelected] = useState<ResearchDetail | null>(null);
  const [query, setQuery] = useState('');
  const [includeWeb, setIncludeWeb] = useState(true);
  const [includeAcademic, setIncludeAcademic] = useState(true);
  const [maxSources, setMaxSources] = useState('8');
  const [requireApproval, setRequireApproval] = useState(true);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');

  async function loadJobs() {
    setLoading(true); setError('');
    try { const result = await api.get<any>('/api/research/jobs?limit=30'); setJobs(result.jobs || []); }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load research jobs.'); }
    finally { setLoading(false); }
  }
  useEffect(() => { void loadJobs(); }, []);

  async function openJob(id: number) {
    setWorking(true); setError('');
    try { const detail = await api.get<ResearchDetail>(`/api/research/jobs/${id}`); setSelected(detail); }
    catch (err) { setError(err instanceof Error ? err.message : 'Could not load research report.'); }
    finally { setWorking(false); }
  }
  async function createJob(e: FormEvent) {
    e.preventDefault(); setWorking(true); setError(''); setSelected(null);
    try {
      const result = await api.post<ResearchDetail>('/api/research/jobs', { query, max_sources: Number(maxSources), include_web: includeWeb, include_academic: includeAcademic, require_approval: requireApproval });
      setSelected(result); setQuery(''); toast('Research job completed and saved for review.', 'success'); await loadJobs();
    } catch (err) { const message = err instanceof Error ? err.message : 'Research could not be completed.'; setError(message); toast(message, 'error'); }
    finally { setWorking(false); }
  }
  async function approveReport(approved: boolean) {
    if (!selected) return;
    setWorking(true);
    try {
      if (selected.approval_request_id) await api.post(`/api/approvals/${selected.approval_request_id}/decision`, { decision: approved ? 'approve' : 'reject', note: approved ? 'Approved from Research Center.' : 'Rejected from Research Center.' });
      else await api.post(`/api/research/jobs/${selected.id}/approval`, { approved });
      toast(approved ? 'Research report approved.' : 'Research report rejected.', 'success');
      await openJob(selected.id); await loadJobs();
    } catch (err) { toast(err instanceof Error ? err.message : 'Could not record the decision.', 'error'); }
    finally { setWorking(false); }
  }
  async function retryIndex() {
    if (!selected) return;
    setWorking(true);
    try { const result = await api.post<ResearchDetail>(`/api/research/jobs/${selected.id}/index`, {}); setSelected(result); toast('Knowledge-base indexing completed.', 'success'); await loadJobs(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Indexing could not be completed.', 'error'); }
    finally { setWorking(false); }
  }

  return <>
    <PageHeader title="Research center" description="Turn broad questions into a structured report with collected sources and traceable evidence." action={<Button variant="secondary" onClick={() => void loadJobs()}><RefreshCw size={16}/> Refresh jobs</Button>} />
    {error && <InlineError message={error}/>}
    <div className="research-layout">
      <div className="stack-gap">
        <Panel title="Start a research job" subtitle="A focused question gives the planner a better starting point"><form className="form-stack" onSubmit={createJob}><Textarea label="Research question" rows={4} placeholder="What evidence supports using retrieval-augmented generation to reduce hallucinations in enterprise assistants?" value={query} onChange={e => setQuery(e.target.value)} required/><div className="check-stack"><label className="check-field"><input type="checkbox" checked={includeWeb} onChange={e => setIncludeWeb(e.target.checked)}/> Search the web</label><label className="check-field"><input type="checkbox" checked={includeAcademic} onChange={e => setIncludeAcademic(e.target.checked)}/> Search academic records</label><label className="check-field"><input type="checkbox" checked={requireApproval} onChange={e => setRequireApproval(e.target.checked)}/> Require approval before saving</label></div><Select label="Maximum sources" value={maxSources} onChange={e => setMaxSources(e.target.value)}><option value="3">3 sources</option><option value="5">5 sources</option><option value="8">8 sources</option><option value="12">12 sources</option><option value="15">15 sources</option></Select><Button type="submit" disabled={working || query.trim().length < 10 || (!includeWeb && !includeAcademic)}><FlaskConical size={16}/> {working ? 'Researching…' : 'Start research'}</Button><p className="field-note">Research runs synchronously in the current API. Longer searches may take some time; keep this page open while the request is running.</p></form></Panel>
        <Panel title="Research history" subtitle={`${jobs.length} saved research jobs`}>{loading ? <Loading/> : jobs.length ? <div className="stack-list">{jobs.map(job => <button className={`research-job-row ${selected?.id === job.id ? 'active' : ''}`} key={job.id} onClick={() => void openJob(job.id)}><div className="list-icon violet-soft"><FileSearch size={17}/></div><div className="list-main"><strong>{job.query}</strong><span>{formatDate(job.created_at)} · Job #{job.id}</span></div><Badge tone={job.status === 'approved' ? 'green' : job.status === 'failed' ? 'red' : job.status === 'awaiting_approval' ? 'amber' : 'neutral'}>{job.status.replaceAll('_', ' ')}</Badge></button>)}</div> : <EmptyState icon={<BookOpen size={22}/>} title="No research yet" description="Start your first research job using the form above."/>}</Panel>
      </div>
      <div className="research-detail-column">
        {working && !selected ? <Panel><Loading label="Collecting sources and preparing your report…"/></Panel> : selected ? <>
          <Panel title="Research report" subtitle={`Job #${selected.id} · ${formatDate(selected.created_at)}`} action={<Badge tone={selected.status === 'approved' ? 'green' : selected.status === 'failed' ? 'red' : 'amber'}>{selected.status.replaceAll('_', ' ')}</Badge>}>
            <h2 className="report-question">{selected.query}</h2>
            {selected.error && <InlineError message={selected.error}/>}
            {selected.report_markdown ? <div className="markdown-content report-markdown"><ReactMarkdown>{selected.report_markdown}</ReactMarkdown></div> : <EmptyState icon={<FileSearch size={22}/>} title="No report content" description="The selected research job has not produced a report."/>}
            {selected.methodology && <div className="methodology-block"><strong>Methodology</strong><p>{selected.methodology}</p></div>}
            {selected.status === 'awaiting_approval' && <div className="approval-strip"><div><ShieldCheck size={18}/><div><strong>Review before saving</strong><span>The report has not yet been saved to Notes or indexed.</span></div></div><div className="button-row"><Button variant="success" disabled={working} onClick={() => void approveReport(true)}>Approve report</Button><Button variant="danger" disabled={working} onClick={() => void approveReport(false)}>Reject</Button></div></div>}
            {selected.status === 'approved' && selected.saved_note_id && <div className="saved-report-strip"><ShieldCheck size={17}/><span>Saved as note #{selected.saved_note_id}</span><Badge tone={selected.indexed_in_knowledge_base ? 'green' : 'amber'}>{selected.indexed_in_knowledge_base ? 'Indexed in knowledge base' : 'Index pending'}</Badge>{!selected.indexed_in_knowledge_base && <Button size="sm" variant="secondary" disabled={working} onClick={() => void retryIndex()}><RefreshCw size={14}/> Retry indexing</Button>}</div>}
          </Panel>
          <Panel title={`Sources (${selected.sources?.length || 0})`} subtitle="Publication date and retrieval date are shown separately">{selected.sources?.length ? <div className="source-card-list">{selected.sources.map(source => <article className="research-source-card" key={source.id}><div className="source-heading"><span className="source-label">{source.citation_label}</span><Badge>{source.source_type}</Badge>{source.peer_reviewed === true && <Badge tone="green">Peer reviewed</Badge>}{source.peer_reviewed === false && <Badge tone="amber">Not confirmed peer reviewed</Badge>}</div><h3>{source.title}</h3><p className="muted">{source.authors?.join(', ') || 'Author not listed'}{source.publication_name ? ` · ${source.publication_name}` : ''}</p><div className="source-dates"><span>Published: {source.publication_date || 'Not available'}</span><span>Retrieved: {formatDate(source.retrieved_at)}</span></div>{source.passage && <details><summary>Evidence passage</summary><p>{source.passage}</p></details>}<a href={source.source_url} target="_blank" rel="noreferrer" className="text-link">Open source <ExternalLink size={13}/></a></article>)}</div> : <EmptyState title="No sources attached" description="This job has no collected source records."/>}</Panel>
        </> : <Panel><EmptyState icon={<FileSearch size={26}/>} title="Select a research job" description="Create a research job or choose one from your history to inspect its report, sources and evidence."/></Panel>}
      </div>
    </div>
  </>;
}
