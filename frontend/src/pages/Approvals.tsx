import { useEffect, useState } from 'react';
import Shell from '../components/Shell';
import { Box, Empty, FormDialog, FormSpec, Stat } from '../components/ui';
import { api, formatDate, formatDay, formatTime } from '../lib/api';
import { useAction, useData } from '../lib/data';
import { Approval, isPending } from '../lib/types';

type Event = { id: number; approval_id: number; event: string; created_at: string; title: string; decision?: string | null; status: string; error?: string | null };

const ACTIONS: Record<string, { risk: [string, string]; workflow: string; service: string; consequence: string }> = {
  delete_document: { risk: ['hi', 'High risk'], workflow: 'Knowledge cleanup', service: 'Documents', consequence: 'The document is permanently removed. This cannot be undone.' },
  bulk_reschedule_reminders: { risk: ['md', 'Medium risk'], workflow: 'Reminder rescheduling', service: 'Reminders', consequence: 'Every listed reminder moves to its new time.' },
  save_research_report: { risk: ['lo', 'Low risk'], workflow: 'Research', service: 'Notes and index', consequence: 'The draft is saved to your notes and added to your knowledge base.' },
};
const about = (a: Approval) => ACTIONS[a.action_type] || { risk: ['md', 'Review'] as [string, string], workflow: a.action_type.replaceAll('_', ' '), service: a.resource_type || 'Workspace', consequence: 'The proposed action is carried out as described.' };
const words = (s: string) => s.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase());

export default function Approvals() {
  const { data, loading, error, reload } = useData<any>({ approvals: '/api/approvals?limit=100', audit: '/api/approvals/audit?limit=40' });
  const run = useAction(reload);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState<FormSpec | null>(null);
  const [graphState, setGraphState] = useState<any>(null);

  const approvals: Approval[] = data.approvals?.approvals || [];
  const events: Event[] = data.audit?.events || [];
  const pending = approvals.filter(isPending);
  const count = (...statuses: string[]) => approvals.filter(a => statuses.includes(a.status)).length;
  const running = count('approved', 'running', 'executing');
  const approved = count('approved', 'completed');
  const rejected = count('rejected', 'cancelled');
  const selected = approvals.find(a => a.id === selectedId) || pending[0] || approvals[0];

  useEffect(() => {
    setGraphState(null);
    if (!selected?.conversation_id) return;
    let live = true;
    api.get<any>(`/api/orchestrator/conversations/${selected.conversation_id}/state`).then(v => live && setGraphState(v)).catch(() => undefined);
    return () => { live = false; };
  }, [selected?.id]);

  const decide = (a: Approval, decision: 'approve' | 'reject') => {
    if (decision === 'approve' && about(a).risk[0] === 'hi' && !window.confirm(`${a.title}\n\n${about(a).consequence}`)) return;
    void run(() => api.post(`/api/approvals/${a.id}/decision`, { decision, note: null }), decision === 'approve' ? 'Approved' : 'Rejected');
  };
  const edit = (a: Approval) => setForm({
    title: 'Edit request', submit: 'Save request',
    fields: [{ name: 'payload', label: 'Proposed action (JSON)', type: 'textarea', value: JSON.stringify(a.payload || {}, null, 2), required: true }, { name: 'note', label: 'Note for the audit record' }],
    onSubmit: v => run(async () => { await api.patch(`/api/approvals/${a.id}/edit`, { payload: JSON.parse(v.payload), note: v.note || null }); }, 'Request updated'),
  });
  const act = (a: Approval, path: 'retry' | 'cancel', done: string) => void run(() => api.post(`/api/approvals/${a.id}/${path}`, {}), done);

  const status = selected?.status || '';
  const waiting = selected ? isPending(selected) : false;
  const nodes: [string, string, string][] = !selected ? [] : [
    ['Request intake', selected.conversation_id ? `Conversation ${selected.conversation_id}` : 'Workspace action', 'done'],
    ['Classification', words(graphState?.state?.intent || selected.action_type), 'done'],
    ['Selected service', about(selected).service, 'done'],
    ['MCP tool invocation', !graphState ? 'Not used for this action' : waiting ? 'Waiting for approval' : words(status), waiting ? 'hold' : graphState ? 'done' : 'todo'],
    ['Final response', status === 'completed' ? graphState?.state?.response?.slice(0, 40) || 'Completed' : ['rejected', 'cancelled', 'failed'].includes(status) ? words(status) : 'Not started', status === 'completed' ? 'done' : 'todo'],
  ];

  return <Shell title="Approvals" className="ap">
    <main className="prod kb">
      <div className="ph"><div><h1>Approvals &amp; Activity</h1><p className="sub">You stay in control. Daykeeper handles the work.</p></div></div>
      {error && <p className="err">{error}</p>}
      <div className="cards">
        <Stat label="Pending Approvals" value={pending.length} sub="waiting for you" icon="clock" />
        <Stat label="Approved Actions" value={approved} sub="recorded" icon="check" />
        <Stat label="Rejected Actions" value={rejected} sub="recorded" icon="close" />
        <Stat label="Active Workflows" value={running + pending.length} sub={`${running} running · ${pending.length} paused`} icon="flow" />
      </div>
      <div className="aq">
        <Box title="PENDING APPROVAL QUEUE">
          <div className="scroll" style={{ maxHeight: 320 }}>{pending.map(a => <div className={`ask ${a.id === selected?.id ? 'on' : ''}`} key={a.id}>
            <div><button className="link" onClick={() => setSelectedId(a.id)}><strong>{a.title}</strong></button><span className={`pri ${about(a).risk[0]}`} style={{ padding: '1px 9px', whiteSpace: 'nowrap' }}>{about(a).risk[1]}</span></div>
            <small>Why: {a.description || about(a).consequence}</small>
            <div><small>{formatDay(a.requested_at)} · {about(a).workflow}</small><span>
              <button className="btn yes" onClick={() => decide(a, 'approve')}>Approve</button>{' '}<button className="btn no" onClick={() => decide(a, 'reject')}>Reject</button>{' '}<button className="btn" onClick={() => edit(a)}>Edit</button></span></div>
          </div>)}</div>
          {!pending.length && <Empty>{loading ? 'Loading…' : 'Nothing is waiting for you.'}</Empty>}
        </Box>
        <div className="col" style={{ gap: 10 }}>
          <Box title="ACTIVITY TIMELINE">
            {events.slice(0, 5).map(e => <div className="act" key={e.id}><small>{formatTime(e.created_at)}</small><span>{words(e.event)}: {e.title.slice(0, 34)}</span></div>)}
            {!events.length && <Empty>Actions appear here as they happen.</Empty>}
          </Box>
          <Box title="WORKFLOW MONITOR">
            <div className="wf">{([['● Running', running, '#67E8F9'], ['Ⅱ Paused for approval', pending.length, '#FCD34D'], ['✓ Completed', count('completed'), '#6EE7B7'], ['✕ Rejected', rejected, '#FDA4AF'], ['! Failed', count('failed'), '#FB923C']] as const).map(([name, n, color]) => <span key={name} style={{ color, borderColor: color }}>{name} {n}</span>)}</div>
          </Box>
        </div>
      </div>
      <Box title="AUDIT HISTORY">
        <div className="au th"><span>Action</span><span>Decision</span><span>Time</span><span>Result</span></div>
        <div className="scroll" style={{ maxHeight: 130 }}>{approvals.filter(a => !isPending(a)).map(a => {
          const last = events.find(e => e.approval_id === a.id);
          return <div className="au" key={a.id}><button className="link" onClick={() => setSelectedId(a.id)}>{a.title}</button>
            <span style={{ color: ['rejected', 'cancelled'].includes(a.status) ? '#FDA4AF' : '#6EE7B7' }}>{['rejected', 'cancelled'].includes(a.status) ? words(a.status) : 'Approved'}</span>
            <small>{formatDate(last?.created_at || a.requested_at)}</small>
            <small>{a.status === 'completed' ? 'Succeeded' : a.status === 'failed' ? `Failed${last?.error ? ` · ${last.error}` : ''}` : ['rejected', 'cancelled'].includes(a.status) ? 'Not executed' : words(a.status)}</small></div>;
        })}</div>
        {!approvals.some(a => !isPending(a)) && <Empty>No decisions yet.</Empty>}
      </Box>
      <Box title={selected ? `WORKFLOW INSPECTOR · ${selected.title.toUpperCase().slice(0, 60)}` : 'WORKFLOW INSPECTOR'}>
        <div className="flow">{nodes.map(([name, value, state]) => <div key={name} className={`nd ${state === 'hold' ? 'hold' : state === 'todo' ? 'todo' : ''}`}><small>{state === 'done' ? '✓' : state === 'hold' ? 'Ⅱ' : '○'} {name}</small>{value}</div>)}</div>
        {!selected && <Empty>Select a request to follow its path.</Empty>}
        {graphState && <details><summary><small>Raw execution state</small></summary><pre className="md">{JSON.stringify(graphState, null, 2)}</pre></details>}
      </Box>
    </main>
    <aside aria-label="Approval details">
      <h2>APPROVAL DETAIL</h2>
      {!selected ? <Empty>No request selected.</Empty> : <>
        <h3>{selected.title}</h3>
        <p>{selected.description}</p>
        <h2 style={{ marginTop: 14 }}>AFFECTED RECORDS</h2>
        <div className="mail"><p style={{ overflowWrap: 'anywhere' }}><span className="muted">Record</span> {words(selected.resource_type || 'workspace')} {selected.resource_id}</p>
          <pre className="md" style={{ maxHeight: 150, whiteSpace: 'pre-wrap' }}>{JSON.stringify(selected.payload || {}, null, 2)}</pre></div>
        <h2>BEFORE YOU APPROVE</h2>
        <div className="note"><p>{about(selected).consequence}</p></div>
        {waiting ? <div className="dec">
          <button className="btn yes" onClick={() => decide(selected, 'approve')}>Approve</button>
          <button className="btn no" onClick={() => decide(selected, 'reject')}>Reject</button>
          <button className="btn wide" onClick={() => edit(selected)}>Edit request</button>
          <button className="btn wide" onClick={() => act(selected, 'cancel', 'Request cancelled')}>Cancel request</button>
        </div> : <><p>Status: <strong>{words(selected.status)}</strong></p>{selected.status === 'failed' && <button className="btn yes" onClick={() => act(selected, 'retry', 'Retrying')}>Retry action</button>}</>}
      </>}
    </aside>
    {form && <FormDialog spec={form} onClose={() => setForm(null)} />}
  </Shell>;
}
