import { FormEvent, useEffect, useState } from 'react';
import { Activity, Bell, Check, CheckCheck, GitBranch, RefreshCw, ShieldCheck, X } from 'lucide-react';
import { api, formatDate } from '../lib/api';
import { Badge, Button, EmptyState, Input, InlineError, Loading, PageHeader, Panel, Textarea } from '../components/ui';
import { useToast } from '../lib/toast';

type Approval = { id: number; title: string; description?: string; status: string; action_type: string; resource_type?: string; resource_id?: string; payload?: Record<string, unknown>; requested_at?: string; conversation_id?: number | null; thread_id?: string | null };
type Notification = { id: number; title: string; message: string; category: string; is_read: boolean; created_at: string };

export default function ApprovalsPage() {
  const toast = useToast();
  const [tab, setTab] = useState<'approvals' | 'notifications' | 'workflow'>('approvals');
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [selected, setSelected] = useState<Approval | null>(null);
  const [audit, setAudit] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [graph, setGraph] = useState<any>(null);
  const [conversationId, setConversationId] = useState('');
  const [workflow, setWorkflow] = useState<any>(null);
  const [mcpWorkflow, setMcpWorkflow] = useState<'memory' | 'productivity' | 'reminder' | 'research'>('productivity');
  const [mcpTools, setMcpTools] = useState<any[]>([]);
  const [mcpLoading, setMcpLoading] = useState(false);
  const [mcpError, setMcpError] = useState('');
  const [editPayload, setEditPayload] = useState('');
  const [decisionNote, setDecisionNote] = useState('');
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');

  async function load() {
    setLoading(true); setError('');
    const results = await Promise.allSettled([api.get<any>('/api/approvals?limit=50'), api.get<any>('/api/notifications?limit=50'), api.get<any>('/api/orchestrator/graph', false)]);
    if (results[0].status === 'fulfilled') setApprovals(results[0].value.approvals || []);
    if (results[1].status === 'fulfilled') setNotifications(results[1].value.notifications || []);
    if (results[2].status === 'fulfilled') setGraph(results[2].value);
    const failures = results.filter(x => x.status === 'rejected');
    if (failures.length === 3) setError('Could not load approvals, notifications or graph information.');
    setLoading(false);
  }
  useEffect(() => { void load(); }, []);

  async function openApproval(item: Approval) {
    setSelected(item); setAudit([]); setDecisionNote('');
    setEditPayload(JSON.stringify(item.payload || {}, null, 2));
    try { const [detail, history] = await Promise.all([api.get<Approval>(`/api/approvals/${item.id}`), api.get<any>(`/api/approvals/${item.id}/audit`)]); setSelected(detail); setEditPayload(JSON.stringify(detail.payload || {}, null, 2)); setAudit(history.events || []); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not load approval details.', 'error'); }
  }
  async function decide(decision: 'approve' | 'reject' | 'edit_requested') {
    if (!selected) return;
    setWorking(true);
    try { await api.post(`/api/approvals/${selected.id}/decision`, { decision, note: decisionNote || null }); toast(decision === 'approve' ? 'Action approved.' : decision === 'reject' ? 'Action rejected.' : 'Edit requested.', 'success'); await refreshSelected(selected.id); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not record decision.', 'error'); }
    finally { setWorking(false); }
  }
  async function saveEditedPayload(e: FormEvent) {
    e.preventDefault(); if (!selected) return;
    setWorking(true);
    try { const payload = JSON.parse(editPayload); await api.patch(`/api/approvals/${selected.id}/edit`, { payload, note: decisionNote || 'Updated from the dashboard.' }); toast('Approval payload updated. It is ready for a new decision.', 'success'); await refreshSelected(selected.id); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Invalid JSON or edit failed.', 'error'); }
    finally { setWorking(false); }
  }
  async function refreshSelected(id: number) { const [detail, history] = await Promise.all([api.get<Approval>(`/api/approvals/${id}`), api.get<any>(`/api/approvals/${id}/audit`)]); setSelected(detail); setAudit(history.events || []); setEditPayload(JSON.stringify(detail.payload || {}, null, 2)); }
  async function action(path: string, message: string) { if (!selected) return; setWorking(true); try { await api.post(`/api/approvals/${selected.id}/${path}`, {}); toast(message, 'success'); await refreshSelected(selected.id); await load(); } catch (err) { toast(err instanceof Error ? err.message : 'Action failed.', 'error'); } finally { setWorking(false); } }
  async function markRead(id: number) { try { await api.post(`/api/notifications/${id}/read`, {}); setNotifications(current => current.map(n => n.id === id ? { ...n, is_read: true } : n)); } catch (err) { toast(err instanceof Error ? err.message : 'Could not mark notification read.', 'error'); } }
  async function markAllRead() { try { await api.post('/api/notifications/read-all', {}); setNotifications(current => current.map(n => ({ ...n, is_read: true }))); toast('All notifications marked as read.', 'success'); } catch (err) { toast(err instanceof Error ? err.message : 'Could not update notifications.', 'error'); } }
  async function inspectWorkflow(e: FormEvent) { e.preventDefault(); setWorking(true); try { const result = await api.get<any>(`/api/orchestrator/conversations/${Number(conversationId)}/state`); setWorkflow(result); } catch (err) { toast(err instanceof Error ? err.message : 'Could not inspect workflow.', 'error'); } finally { setWorking(false); } }
  async function discoverMcpTools() {
    setMcpLoading(true); setMcpError('');
    try { const result = await api.get<any>(`/api/mcp/tools?workflow=${mcpWorkflow}`); setMcpTools(result.tools || []); }
    catch (err) { setMcpTools([]); setMcpError(err instanceof Error ? err.message : 'MCP tool discovery failed.'); }
    finally { setMcpLoading(false); }
  }
  useEffect(() => { if (tab === 'workflow') void discoverMcpTools(); }, [tab, mcpWorkflow]);

  const pending = approvals.filter(a => ['pending', 'edit_requested'].includes(a.status));
  const past = approvals.filter(a => !['pending', 'edit_requested'].includes(a.status));
  return <>
    <PageHeader title="Approvals & activity" description="Review important actions, follow notification history and inspect LangGraph execution." action={<Button variant="secondary" onClick={() => void load()}><RefreshCw size={16}/> Refresh</Button>} />
    {error && <InlineError message={error}/>}
    <div className="section-tabs">{([['approvals','Approval inbox'],['notifications','Notifications'],['workflow','Workflow inspector']] as const).map(([key,label]) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{label}</button>)}</div>
    {loading ? <Loading/> : <>
      {tab === 'approvals' && <div className="approval-layout"><div className="stack-gap"><Panel title="Waiting for you" subtitle={`${pending.length} pending decisions`}>{pending.length ? <div className="stack-list">{pending.map(item => <button className={`approval-list-item ${selected?.id === item.id ? 'active' : ''}`} key={item.id} onClick={() => void openApproval(item)}><div className="list-icon amber-soft"><ShieldCheck size={17}/></div><div className="list-main"><strong>{item.title}</strong><span>{item.action_type.replaceAll('_', ' ')} · #{item.id}</span></div><Badge tone="amber">{item.status.replaceAll('_',' ')}</Badge></button>)}</div> : <EmptyState icon={<CheckCheck size={22}/>} title="No pending approvals" description="Actions that require your decision will appear here."/>}</Panel><Panel title="Decision history" subtitle="Previously resolved requests">{past.length ? <div className="stack-list">{past.map(item => <button className={`approval-list-item ${selected?.id === item.id ? 'active' : ''}`} key={item.id} onClick={() => void openApproval(item)}><div className="list-icon green-soft"><CheckCircle2Icon/></div><div className="list-main"><strong>{item.title}</strong><span>#{item.id} · {item.action_type.replaceAll('_',' ')}</span></div><Badge tone={item.status === 'completed' || item.status === 'approved' ? 'green' : item.status === 'rejected' ? 'red' : 'neutral'}>{item.status}</Badge></button>)}</div> : <p className="muted">No completed decisions yet.</p>}</Panel></div>
        <div className="stack-gap">{selected ? <><Panel title={selected.title} subtitle={`Approval #${selected.id} · ${selected.action_type.replaceAll('_',' ')}`} action={<Badge tone={selected.status === 'pending' || selected.status === 'edit_requested' ? 'amber' : 'green'}>{selected.status}</Badge>}><p className="approval-description">{selected.description || 'Review the action details before deciding.'}</p><div className="approval-detail-grid"><div><span>Resource</span><strong>{selected.resource_type || '—'} {selected.resource_id ? `#${selected.resource_id}` : ''}</strong></div><div><span>Conversation</span><strong>{selected.conversation_id || 'Not linked'}</strong></div><div><span>Requested</span><strong>{formatDate(selected.requested_at)}</strong></div></div><div className="payload-view"><strong>Proposed action payload</strong><pre>{JSON.stringify(selected.payload || {}, null, 2)}</pre></div>{['pending','edit_requested'].includes(selected.status) && <div className="form-stack approval-actions-form"><Textarea label="Decision note (optional)" rows={2} value={decisionNote} onChange={e => setDecisionNote(e.target.value)} placeholder="Add a note for the audit record"/><div className="button-row"><Button variant="success" disabled={working} onClick={() => void decide('approve')}><Check size={15}/> Approve</Button><Button variant="danger" disabled={working} onClick={() => void decide('reject')}><X size={15}/> Reject</Button><Button variant="secondary" disabled={working} onClick={() => void decide('edit_requested')}>Request edit</Button></div><form className="edit-payload-form" onSubmit={saveEditedPayload}><Textarea label="Edit proposed payload (JSON)" rows={5} value={editPayload} onChange={e => setEditPayload(e.target.value)}/><Button type="submit" variant="secondary" disabled={working}>Save edited payload</Button></form></div>}{selected.status === 'failed' && <Button variant="secondary" onClick={() => void action('retry','Action retry requested.')}>Retry action</Button>}{selected.status === 'pending' && <Button variant="ghost" onClick={() => void action('cancel','Approval cancelled.')}>Cancel request</Button>}</Panel><Panel title="Audit trail" subtitle="Recorded approval events">{audit.length ? <div className="timeline">{audit.map((event:any, index:number) => <div className="timeline-item" key={event.id || index}><span className="timeline-dot"/><div><strong>{String(event.event || event.action || 'Event').replaceAll('_',' ')}</strong><p>{formatDate(event.created_at || event.timestamp)} {event.details ? `· ${JSON.stringify(event.details)}` : ''}</p></div></div>)}</div> : <p className="muted">No audit entries returned.</p>}</Panel></> : <Panel><EmptyState icon={<ShieldCheck size={24}/>} title="Select an approval" description="Choose a pending or completed approval to inspect its action payload and audit trail."/></Panel>}</div></div>}
      {tab === 'notifications' && <Panel title="Notification inbox" subtitle={`${notifications.filter(n => !n.is_read).length} unread notifications`} action={<Button size="sm" variant="secondary" onClick={() => void markAllRead()}><CheckCheck size={15}/> Mark all read</Button>}>{notifications.length ? <div className="notification-list">{notifications.map(n => <div className={`notification-row ${n.is_read ? 'read' : ''}`} key={n.id}><span className={`notification-mark ${n.is_read ? '' : 'notification-mark-unread'}`}/><div className="notification-row-body"><strong>{n.title}</strong><p>{n.message}</p><small>{formatDate(n.created_at)}</small></div><Badge>{n.category}</Badge>{!n.is_read && <Button size="sm" variant="ghost" onClick={() => void markRead(n.id)}>Mark read</Button>}</div>)}</div> : <EmptyState icon={<Bell size={22}/>} title="Inbox is empty" description="Your in-app notifications will appear here."/>}</Panel>}
      {tab === 'workflow' && <div className="stack-gap"><div className="workflow-layout"><div className="stack-gap"><Panel title="Orchestrator graph" subtitle={graph?.name || 'Graph inspection endpoint'}>{graph ? <><div className="graph-nodes">{(graph.nodes || []).map((node:string) => <span className="graph-node" key={node}>{node}</span>)}</div><div className="graph-edge-list"><strong>{graph.edges?.length || 0} transitions</strong>{(graph.edges || []).map((edge:any,index:number) => <div key={index}><span>{edge.from}</span><span className="edge-arrow">→</span><span>{edge.to}</span></div>)}</div></> : <p className="muted">Graph structure is not available.</p>}</Panel></div><Panel title="Inspect a conversation run" subtitle="Checkpoint data is stored in PostgreSQL and associated with the conversation ID"><form className="form-stack" onSubmit={inspectWorkflow}><Input label="Conversation ID" type="number" min="1" value={conversationId} onChange={e => setConversationId(e.target.value)} placeholder="e.g. 12" required/><Button type="submit" disabled={working || !conversationId}><GitBranch size={16}/> Inspect execution state</Button></form>{workflow && <div className="workflow-state"><div className="workflow-state-header"><Badge tone="green">State loaded</Badge><span>Thread: {workflow.thread_id}</span></div><pre>{JSON.stringify(workflow, null, 2)}</pre></div>}</Panel></div><Panel title="MCP tool discovery" subtitle="Inspect only the tools approved for each Daykeeper workflow" action={<Badge tone={mcpError ? 'red' : 'green'}>{mcpError ? 'Unavailable' : `${mcpTools.length} tools`}</Badge>}><div className="mcp-discovery-toolbar"><label className="field"><span className="field-label">Workflow</span><select className="input select" value={mcpWorkflow} onChange={e => setMcpWorkflow(e.target.value as typeof mcpWorkflow)}><option value="memory">Memory</option><option value="productivity">Productivity</option><option value="reminder">Reminders</option><option value="research">Research</option></select></label><Button variant="secondary" size="sm" onClick={() => void discoverMcpTools()} disabled={mcpLoading}><RefreshCw size={14}/> {mcpLoading ? 'Discovering…' : 'Refresh tools'}</Button></div>{mcpError && <InlineError message={mcpError} />}{mcpLoading ? <Loading label="Discovering approved MCP tools…"/> : mcpTools.length ? <div className="mcp-tool-grid">{mcpTools.map(tool => <article className="mcp-tool-card" key={tool.name}><div><strong>{tool.name}</strong><Badge tone="blue">Approved</Badge></div><p>{tool.description || 'No description provided.'}</p><details><summary>Input schema</summary><pre>{JSON.stringify(tool.input_schema || {}, null, 2)}</pre></details></article>)}</div> : !mcpError ? <EmptyState title="No tools discovered" description="No tools are currently exposed for this workflow."/> : null}</Panel></div>}
    </>}
  </>;
}
function CheckCircle2Icon() { return <CheckCheck size={17}/>; }
