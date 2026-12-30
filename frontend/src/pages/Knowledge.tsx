import { DragEvent, FormEvent, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { useNavigate } from 'react-router-dom';
import Shell from '../components/Shell';
import { Box, Empty, FormDialog, FormSpec, Icon, IconName, Modal } from '../components/ui';
import { api, formatDate, formatDay } from '../lib/api';
import { useAction, useData } from '../lib/data';
import { useToast } from '../lib/toast';

type Match = { chunk_id: string; text: string; source_type: string; source_id: number; source_name: string; page_number?: number | null; section?: string | null };
type Item = { key: string; id: number; kind: string; name: string; type: string; at?: string; status?: string; ok?: boolean; pages?: number | null; body?: string; included?: boolean; size?: number };
const CATS: [string, string, IconName][] = [['document', 'Documents', 'doc'], ['note', 'Notes', 'note'], ['memory', 'Saved Memories', 'memory'], ['conversation', 'Conversations', 'chat'], ['report', 'Research Reports', 'search']];
const icon = (kind: string) => CATS.find(c => c[0] === kind)![2];

export default function Knowledge() {
  const toast = useToast();
  const navigate = useNavigate();
  const { data, loading, error, reload } = useData<any>({ prefs: '/api/preferences', documents: '/api/documents', notes: '/api/notes', memories: '/api/memories', conversations: '/api/conversations', research: '/api/research/jobs?limit=50' });
  const run = useAction(reload);
  const [category, setCategory] = useState('document');
  const [query, setQuery] = useState('');
  const [asked, setAsked] = useState('');
  const [matches, setMatches] = useState<Match[]>([]);
  const [answer, setAnswer] = useState('');
  const [busy, setBusy] = useState('');
  const [selectedKey, setSelectedKey] = useState('');
  const [related, setRelated] = useState<Match[]>([]);
  const [form, setForm] = useState<FormSpec | null>(null);
  const [reading, setReading] = useState<Item | null>(null);
  const [over, setOver] = useState(false);
  const picker = useRef<HTMLInputElement>(null);

  const reports = (data.research?.jobs || []).filter((j: any) => j.status === 'approved');
  const items: Record<string, Item[]> = {
    document: (data.documents?.documents || []).map((d: any) => ({ key: `document-${d.id}`, id: d.id, kind: 'document', name: d.filename, type: d.filename.split('.').pop().toUpperCase(), at: d.created_at, pages: d.page_count, size: d.size_bytes, ok: !!d.indexed_at, status: d.indexed_at ? 'Indexed' : 'Not indexed yet' })),
    note: (data.notes?.notes || []).map((n: any) => ({ key: `note-${n.id}`, id: n.id, kind: 'note', name: n.title, type: 'Note', at: n.created_at, body: n.content })),
    memory: (data.memories?.memories || []).map((n: any) => ({ key: `memory-${n.id}`, id: n.id, kind: 'memory', name: n.title, type: 'Memory', at: n.created_at, body: n.content })),
    conversation: (data.conversations?.conversations || []).map((c: any) => ({ key: `conversation-${c.id}`, id: c.id, kind: 'conversation', name: c.title, type: 'Conversation', at: c.updated_at, included: c.include_in_knowledge_base, ok: c.include_in_knowledge_base, status: c.include_in_knowledge_base ? 'In search' : 'Excluded' })),
    report: reports.map((j: any) => ({ key: `report-${j.id}`, id: j.id, kind: 'report', name: j.query, type: 'Report', at: j.created_at, ok: j.indexed_in_knowledge_base, status: j.indexed_in_knowledge_base ? 'Indexed' : 'Not indexed yet' })),
  };
  const every = Object.values(items).flat();
  const selected = every.find(i => i.key === selectedKey) || items[category][0];
  const recent = [...every].sort((a, b) => Date.parse(b.at || '') - Date.parse(a.at || '')).slice(0, 3);
  const search = (text: string, top_k: number) => api.post<{ matches: Match[] }>('/api/knowledge-base/search', { query: text, top_k, source_type: data.prefs?.knowledge_source && data.prefs.knowledge_source !== 'all' ? data.prefs.knowledge_source : null });

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setBusy('search'); setAnswer('');
    await run(async () => { setMatches((await search(query, 5)).matches); setAsked(query); });
    setBusy('');
  }
  async function summarise() {
    setBusy('answer');
    await run(async () => setAnswer((await api.post<any>('/api/knowledge-base/ask', { query: asked, top_k: 5, source_type: null })).answer));
    setBusy('');
  }
  async function upload(files: FileList | null) {
    for (const file of Array.from(files || [])) {
      const body = new FormData();
      body.append('file', file);
      await run(() => api.upload('/api/documents/upload', body), `Uploaded ${file.name}. Rebuild the index to search it.`);
    }
    if (picker.current) picker.current.value = '';
  }
  async function rebuild() {
    setBusy('index');
    await run(async () => { const r = await api.post<any>('/api/knowledge-base/reindex', {}); toast(`Index rebuilt: ${r.chunks ?? 0} passages`, 'success'); });
    setBusy('');
  }
  function select(item: Item) {
    setSelectedKey(item.key); setRelated([]);
    void search(item.name, 8).then(r => setRelated(r.matches.filter(m => !(m.source_type === item.kind && m.source_id === item.id)).slice(0, 3))).catch(() => undefined);
  }
  const create = () => {
    const memory = category === 'memory';
    setForm({ title: memory ? 'Save a memory' : 'New note', submit: memory ? 'Save memory' : 'Save note', fields: [{ name: 'title', label: 'Title', required: true }, { name: 'content', label: 'Content', type: 'textarea', required: true }],
      onSubmit: v => run(() => api.post(memory ? '/api/memories' : '/api/notes', v), 'Saved') });
  };
  const remove = (item: Item) => {
    if (!window.confirm(item.kind === 'document' ? 'Request deletion? It will wait for your approval.' : `Delete "${item.name}"?`)) return;
    void run(() => api.delete(`/api/${{ document: 'documents', note: 'notes', memory: 'memories' }[item.kind]}/${item.id}`), item.kind === 'document' ? 'Waiting in Approvals' : 'Deleted');
  };
  const drag = { onDragOver: (e: DragEvent) => { e.preventDefault(); setOver(true); }, onDragLeave: () => setOver(false), onDrop: (e: DragEvent) => { e.preventDefault(); setOver(false); void upload(e.dataTransfer.files); } };

  return <Shell title="Knowledge Base">
    <main className="prod kb">
      <div className="ph">
        <div><h1>My Knowledge</h1><p className="sub">Everything you’ve saved, organized and remembered.</p></div>
        <div className="acts"><button className="goal" disabled={busy === 'index'} onClick={() => void rebuild()}><Icon name="loop" size={14} />{busy === 'index' ? 'Rebuilding…' : 'Rebuild Knowledge Index'}</button><button className="create" onClick={() => picker.current?.click()}><Icon name="upload" />Upload Document</button></div>
      </div>
      <input ref={picker} type="file" hidden multiple accept=".pdf,.docx,.txt" onChange={e => void upload(e.target.files)} />
      {error && <p className="err">{error}</p>}
      <form className="sr" onSubmit={submit}><Icon name="search" /><input type="search" aria-label="Search your knowledge" placeholder="Search your knowledge by meaning..." value={query} onChange={e => setQuery(e.target.value)} /><button disabled={busy === 'search'}>{busy === 'search' ? 'Searching…' : 'Search'}</button></form>
      <div className="cts">{CATS.map(([key, name, ic]) => <button key={key} className="ct" aria-pressed={category === key} style={category === key ? { borderColor: '#8B5CF6', color: '#fff' } : undefined} onClick={() => setCategory(key)}><Icon name={ic} size={15} />{name}<b>{items[key].length}</b></button>)}</div>
      <div className="up">
        <button className={`drop ${over ? 'over' : ''}`} onClick={() => picker.current?.click()} {...drag}><Icon name="upload" size={28} /><strong>Drop documents here</strong><small>PDF, DOCX or TXT<br />or click to browse</small></button>
        <Box title={asked ? `AI SEARCH RESULTS · “${asked}”` : 'AI SEARCH RESULTS'}>
          <div className="scroll">
            {answer && <div className="md"><ReactMarkdown>{answer}</ReactMarkdown></div>}
            {matches.map((m, i) => <div className="hit" key={m.chunk_id}>“{m.text.slice(0, 220)}{m.text.length > 220 ? '…' : ''}”<small><span>{m.source_name}{m.page_number ? ` · Page ${m.page_number}` : m.section ? ` · ${m.section}` : ''}</span><span className="ref">Source [{i + 1}]</span></small></div>)}
            {!matches.length && <Empty>{asked ? 'No matching passages. Rebuild the index if you added something new.' : 'Search to see passages from your saved knowledge.'}</Empty>}
          </div>
          {matches.length > 0 && <button className="btn" disabled={busy === 'answer'} onClick={() => void summarise()}>{busy === 'answer' ? 'Writing…' : 'Write an answer from these sources'}</button>}
        </Box>
      </div>
      <section>
        <div className="legend"><h2>DOCUMENT LIBRARY · {CATS.find(c => c[0] === category)![1].toUpperCase()}</h2>{(category === 'note' || category === 'memory') && <button className="btn" onClick={create}>Add {category}</button>}</div>
        <div className="lib scroll">
          {items[category].map(i => <button className={`dc ${selected?.key === i.key ? 'sel' : ''}`} key={i.key} onClick={() => select(i)}>
            <span className="chip"><Icon name={icon(i.kind)} size={16} /></span><p>{i.name}</p>
            <small>{i.type}{i.pages ? ` · ${i.pages} pages` : ''}</small><small>{i.kind === 'document' ? 'Uploaded' : 'Saved'} {formatDay(i.at)}</small>
            {i.status && <small className={i.ok ? 'ok' : 'wip'}>● {busy === 'index' && !i.ok ? 'Indexing…' : i.status}</small>}
          </button>)}
        </div>
        {!items[category].length && <Empty>{loading ? 'Loading…' : 'Nothing here yet.'}</Empty>}
      </section>
      <Box title="RECENTLY SAVED">
        <div className="rs">{recent.map(i => <div key={i.key}><span className="chip"><Icon name={icon(i.kind)} size={15} /></span><button className="link" onClick={() => { setCategory(i.kind); select(i); }}>{i.name}<small>{i.type} · {formatDay(i.at)}</small></button></div>)}</div>
        {!recent.length && <Empty>Your latest saves will show here.</Empty>}
      </Box>
    </main>
    <aside aria-label="Selected document">
      <h2>SELECTED DOCUMENT</h2>
      {!selected ? <Empty>Select an item to see its details.</Empty> : <>
        <div className="pv"><Icon name={icon(selected.kind)} size={44} /></div>
        <h3>{selected.name}</h3>
        <dl>
          <div><dt>Type</dt><dd>{selected.type}</dd></div>
          {selected.pages ? <div><dt>Pages</dt><dd>{selected.pages}</dd></div> : null}
          {selected.size ? <div><dt>Size</dt><dd>{Math.ceil(selected.size / 1024)} KB</dd></div> : null}
          <div><dt>Saved</dt><dd>{formatDate(selected.at)}</dd></div>
          {selected.status && <div><dt>Status</dt><dd className={selected.ok ? 'ok' : 'wip'}>{selected.status}</dd></div>}
        </dl>
        {selected.body && <p className="md" style={{ maxHeight: 90 }}>{selected.body}</p>}
        <div className="row-btns" style={{ justifyContent: 'flex-start', marginBottom: 14 }}>
          {selected.kind === 'conversation' && <><button className="btn" onClick={() => void run(() => api.patch(`/api/conversations/${selected.id}/knowledge-base`, { include_in_knowledge_base: !selected.included }), 'Updated. Rebuild the index to apply.')}>{selected.included ? 'Exclude from search' : 'Include in search'}</button><button className="btn" onClick={() => navigate(`/assistant?conversation_id=${selected.id}`)}>Open</button></>}
          {selected.kind === 'report' && <button className="btn" onClick={() => navigate(`/research?job=${selected.id}`)}>Open report</button>}
          {selected.body && <button className="btn" onClick={() => setReading(selected)}>Read all</button>}
          {['document', 'note', 'memory'].includes(selected.kind) && <button className="btn no" onClick={() => remove(selected)}>Delete</button>}
        </div>
        <h2>RELEVANT REFERENCES</h2>
        <ul>{related.map(m => <li key={m.chunk_id}><b style={{ background: '#A78BFA' }} /><div><p>{m.source_name}</p><small>{m.page_number ? `Page ${m.page_number}` : m.source_type}</small></div></li>)}</ul>
        {!related.length && <Empty>{selectedKey ? 'No related passages found.' : 'Click an item to find related passages.'}</Empty>}
        <button className="talk" onClick={() => navigate(`/assistant?prompt=${encodeURIComponent(`Using my saved knowledge, tell me about "${selected.name}"`)}`)}>Ask Daykeeper about this</button>
      </>}
    </aside>
    {reading && <Modal title={reading.name} onClose={() => setReading(null)}><p style={{ whiteSpace: 'pre-wrap' }}>{reading.body}</p></Modal>}
    {form && <FormDialog spec={form} onClose={() => setForm(null)} />}
  </Shell>;
}
