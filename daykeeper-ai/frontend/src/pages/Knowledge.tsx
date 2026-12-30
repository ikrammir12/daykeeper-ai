import { FormEvent, useEffect, useState } from 'react';
import { BookOpen, FileText, FolderOpen, MessageSquare, Plus, RefreshCw, Search, UploadCloud } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { api, formatDate } from '../lib/api';
import { Badge, Button, EmptyState, Input, InlineError, Loading, PageHeader, Panel, Select, Textarea } from '../components/ui';
import { useToast } from '../lib/toast';

type DocumentItem = { id: number; filename: string; size_bytes: number; content_type: string };
type Note = { id: number; title: string; content: string };
type Conversation = { id: number; title: string; include_in_knowledge_base: boolean; updated_at?: string };
type Source = { label: string; source_type: string; source_name: string; page_number?: number | null; section?: string | null; source_ref?: string };

export default function KnowledgePage() {
  const toast = useToast();
  const [tab, setTab] = useState<'search' | 'files' | 'notes' | 'conversations'>('search');
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState('');
  const [sources, setSources] = useState<Source[]>([]);
  const [searching, setSearching] = useState(false);
  const [sourceType, setSourceType] = useState('');
  const [topK, setTopK] = useState('5');
  const [file, setFile] = useState<File | null>(null);
  const [noteForm, setNoteForm] = useState({ title: '', content: '' });
  const [reindexing, setReindexing] = useState(false);

  async function load() {
    setLoading(true); setError('');
    const results = await Promise.allSettled([api.get<any>('/api/documents'), api.get<any>('/api/notes'), api.get<any>('/api/conversations')]);
    if (results[0].status === 'fulfilled') setDocuments(results[0].value.documents || []);
    if (results[1].status === 'fulfilled') setNotes(results[1].value.notes || []);
    if (results[2].status === 'fulfilled') setConversations(results[2].value.conversations || []);
    const failed = results.filter(x => x.status === 'rejected');
    if (failed.length === results.length) setError('Knowledge base endpoints could not be reached.');
    setLoading(false);
  }
  useEffect(() => { void load(); }, []);

  async function uploadFile(e: FormEvent) {
    e.preventDefault(); if (!file) return;
    try { const form = new FormData(); form.append('file', file); const result = await api.upload<any>('/api/documents/upload', form); toast(`Uploaded ${result.filename || file.name}. Re-index to make it searchable.`, 'success'); setFile(null); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Upload failed.', 'error'); }
  }
  async function createNote(e: FormEvent) {
    e.preventDefault();
    try { await api.post('/api/notes', noteForm); toast('Note saved. Re-index to include it in semantic search.', 'success'); setNoteForm({ title: '', content: '' }); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not save note.', 'error'); }
  }
  async function runReindex() {
    setReindexing(true);
    try { const result = await api.post<any>('/api/knowledge-base/reindex', {}); toast(`Knowledge index rebuilt: ${result.chunks ?? 0} chunks.`, 'success'); }
    catch (err) { toast(err instanceof Error ? err.message : 'Re-index failed.', 'error'); }
    finally { setReindexing(false); }
  }
  async function askKnowledge(e: FormEvent) {
    e.preventDefault(); setSearching(true); setAnswer(''); setSources([]);
    try { const result = await api.post<any>('/api/knowledge-base/ask', { query, top_k: Number(topK), source_type: sourceType || null }); setAnswer(result.answer || 'No answer was returned.'); setSources(result.sources || []); }
    catch (err) { toast(err instanceof Error ? err.message : 'Knowledge search failed.', 'error'); }
    finally { setSearching(false); }
  }
  async function toggleConversation(item: Conversation) {
    try { await api.patch(`/api/conversations/${item.id}/knowledge-base`, { include_in_knowledge_base: !item.include_in_knowledge_base }); toast(item.include_in_knowledge_base ? 'Conversation removed from the index selection.' : 'Conversation selected. Re-index to include it.', 'success'); await load(); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not update conversation selection.', 'error'); }
  }
  async function requestDeleteDocument(id: number) {
    if (!window.confirm('Request permanent deletion? Daykeeper will create an approval request first.')) return;
    try { const result = await api.delete<any>(`/api/documents/${id}`); toast(`Deletion is waiting for approval #${result.approval_id}.`, 'info'); }
    catch (err) { toast(err instanceof Error ? err.message : 'Could not request deletion.', 'error'); }
  }

  return <>
    <PageHeader title="Knowledge base" description="Your saved documents, notes and selected conversations, searchable by meaning." action={<Button variant="secondary" onClick={() => void runReindex()} disabled={reindexing}><RefreshCw size={16} className={reindexing ? 'spin' : ''}/> {reindexing ? 'Re-indexing…' : 'Rebuild index'}</Button>} />
    {error && <InlineError message={error}/>}
    <div className="section-tabs">{([['search','Ask & search'],['files','Documents'],['notes','Notes'],['conversations','Conversations']] as const).map(([key,label]) => <button key={key} className={tab === key ? 'active' : ''} onClick={() => setTab(key)}>{label}</button>)}</div>
    {loading ? <Loading/> : <>
      {tab === 'search' && <div className="knowledge-search-layout"><Panel title="Ask your saved knowledge" subtitle="Answers are grounded in retrieved chunks and include source references."><form className="form-stack" onSubmit={askKnowledge}><Textarea label="What do you want to know?" rows={3} value={query} onChange={e => setQuery(e.target.value)} placeholder="What did I save about my project architecture?" required/><div className="field-row"><Select label="Source type" value={sourceType} onChange={e => setSourceType(e.target.value)}><option value="">All sources</option><option value="document">Documents</option><option value="note">Notes</option><option value="conversation">Conversations</option></Select><Select label="Sources to retrieve" value={topK} onChange={e => setTopK(e.target.value)}><option value="3">3</option><option value="5">5</option><option value="8">8</option><option value="10">10</option></Select></div><Button type="submit" disabled={!query.trim() || searching}><Search size={16}/> {searching ? 'Searching…' : 'Ask Daykeeper'}</Button></form></Panel><div className="stack-gap"><Panel title="Answer" subtitle="Grounded response from your own indexed content">{searching ? <Loading label="Retrieving relevant knowledge…"/> : answer ? <div className="markdown-content"><ReactMarkdown>{answer}</ReactMarkdown></div> : <EmptyState icon={<BookOpen size={22}/>} title="Your answer will appear here" description="Ask a question to retrieve relevant documents, notes and selected conversations."/>}</Panel>{sources.length > 0 && <Panel title="References" subtitle="Sources returned by the knowledge service"><div className="stack-list">{sources.map((source, index) => <div className="source-row" key={`${source.label}-${index}`}><span className="source-label">{source.label}</span><div className="list-main"><strong>{source.source_name}</strong><span>{source.source_type}{source.page_number ? ` · Page ${source.page_number}` : ''}{source.section ? ` · ${source.section}` : ''}</span></div><Badge>{source.source_type}</Badge></div>)}</div></Panel>}</div></div>}
      {tab === 'files' && <div className="content-two-column"><Panel title="Your documents" subtitle={`${documents.length} uploaded files · PDF, DOCX and TXT`}>{documents.length ? <div className="stack-list">{documents.map(doc => <div className="list-row" key={doc.id}><div className="list-icon blue-soft"><FileText size={17}/></div><div className="list-main"><strong>{doc.filename}</strong><span>{formatSize(doc.size_bytes)} · {doc.content_type}</span></div><button className="icon-button subtle-danger" title="Request deletion" onClick={() => void requestDeleteDocument(doc.id)}>×</button></div>)}</div> : <EmptyState icon={<FolderOpen size={22}/>} title="No documents uploaded" description="Add a PDF, Word document or text file to your knowledge base."/>}</Panel><Panel title="Upload a document" subtitle="Files are stored as originals; Chroma stores the searchable index"><form className="form-stack" onSubmit={uploadFile}><label className="upload-zone"><UploadCloud size={28}/><strong>{file?.name || 'Choose a document'}</strong><span>PDF, DOCX or TXT · maximum 10 MB</span><input type="file" accept=".pdf,.docx,.txt,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={e => setFile(e.target.files?.[0] || null)}/></label><Button type="submit" disabled={!file}><UploadCloud size={16}/> Upload file</Button><p className="field-note">After uploading, use “Rebuild index” to make this file searchable.</p></form></Panel></div>}
      {tab === 'notes' && <div className="content-two-column"><Panel title="Saved notes" subtitle={`${notes.length} notes stored in PostgreSQL`}>{notes.length ? <div className="note-grid">{notes.map(note => <article className="note-card" key={note.id}><div className="note-card-icon"><FileText size={17}/></div><h3>{note.title}</h3><p>{note.content}</p></article>)}</div> : <EmptyState icon={<FileText size={22}/>} title="No notes yet" description="Create a note to keep information close at hand."/>}</Panel><Panel title="Create a note" subtitle="Save information to your personal library"><form className="form-stack" onSubmit={createNote}><Input label="Title" placeholder="Note title" value={noteForm.title} onChange={e => setNoteForm(v => ({ ...v, title: e.target.value }))} required/><Textarea label="Content" rows={8} placeholder="Write or paste your note…" value={noteForm.content} onChange={e => setNoteForm(v => ({ ...v, content: e.target.value }))} required/><Button type="submit" disabled={!noteForm.title.trim() || !noteForm.content.trim()}><Plus size={16}/> Save note</Button><p className="field-note">Rebuild the index after saving to include new notes in semantic retrieval.</p></form></Panel></div>}
      {tab === 'conversations' && <Panel title="Select conversations for knowledge search" subtitle="Only selected conversations are included when the vector index is rebuilt.">{conversations.length ? <div className="stack-list">{conversations.map(item => <div className="list-row" key={item.id}><div className="list-icon violet-soft"><MessageSquare size={17}/></div><div className="list-main"><strong>{item.title || `Conversation ${item.id}`}</strong><span>{item.updated_at ? `Updated ${formatDate(item.updated_at)}` : `Conversation #${item.id}`}</span></div><label className="switch-label"><input type="checkbox" checked={item.include_in_knowledge_base} onChange={() => void toggleConversation(item)}/><span>Include</span></label></div>)}</div> : <EmptyState icon={<MessageSquare size={22}/>} title="No conversations saved" description="Start a chat with Daykeeper, then choose which conversations should be searchable."/>}</Panel>}
    </>}
  </>;
}
function formatSize(bytes: number) { if (!bytes) return '0 B'; const unit = ['B','KB','MB']; const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), 2); return `${(bytes / Math.pow(1024,index)).toFixed(index ? 1 : 0)} ${unit[index]}`; }
