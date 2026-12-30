import type { FormEvent } from 'react';
import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AudioLines,
  Bot,
  Headphones,
  History,
  LoaderCircle,
  MessageSquare,
  Mic,
  MicOff,
  Plus,
  Send,
  Sparkles,
  Volume2,
  VolumeX,
  Waves,
  X,
} from 'lucide-react';
import { api, formatDate } from '../lib/api';
import { Badge, Button, EmptyState, Loading, PageHeader } from '../components/ui';
import { useToast } from '../lib/toast';

type Conversation = { id: number; title: string; created_at?: string; updated_at?: string };
type Message = { id: number; role: 'user' | 'assistant'; content: string; created_at?: string };
type VoiceStatus = 'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking';
type MessageSource = 'text' | 'voice';

const SILENCE_END_MS = 950;
const MIN_SPEECH_MS = 320;
const VOICE_THRESHOLD = 0.018;

export default function AssistantPage() {
  const toast = useToast();
  const [searchParams] = useSearchParams();
  const requestedConversationId = Number(searchParams.get('conversation_id') || 0);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [pendingClarification, setPendingClarification] = useState(false);
  const [workflowStatus, setWorkflowStatus] = useState('');
  const [error, setError] = useState('');
  const [voiceMode, setVoiceMode] = useState(true);
  const [voiceSessionActive, setVoiceSessionActive] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus>('idle');
  const [lastTranscript, setLastTranscript] = useState('');
  const [speechEnabled, setSpeechEnabled] = useState(true);
  const [historyOpen, setHistoryOpen] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);
  const conversationIdRef = useRef<number | null>(null);
  const pendingClarificationRef = useRef(false);
  const sendingRef = useRef(false);
  const speechEnabledRef = useRef(true);
  const voiceSessionActiveRef = useRef(false);
  const voiceBusyRef = useRef(false);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const animationFrameRef = useRef<number | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const speechStartedAtRef = useRef<number | null>(null);
  const silenceStartedAtRef = useRef<number | null>(null);

  useEffect(() => { conversationIdRef.current = conversationId; }, [conversationId]);
  useEffect(() => { pendingClarificationRef.current = pendingClarification; }, [pendingClarification]);
  useEffect(() => { speechEnabledRef.current = speechEnabled; }, [speechEnabled]);

  useEffect(() => {
    if (!historyOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setHistoryOpen(false);
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [historyOpen]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const result = await api.get<any>('/api/conversations');
        if (!active) return;
        const items: Conversation[] = result.conversations || [];
        setConversations(items);
        const selected = items.find(item => item.id === requestedConversationId) || items[0];
        if (selected) {
          conversationIdRef.current = selected.id;
          setConversationId(selected.id);
          const history = await api.get<any>(`/api/conversations/${selected.id}/messages`);
          if (active) setMessages(history.messages || []);
        } else {
          conversationIdRef.current = null;
          setConversationId(null);
          setMessages([]);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Could not connect to Daykeeper.');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [requestedConversationId]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, sending]);

  function releaseVoiceResources() {
    if (animationFrameRef.current !== null) {
      cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
    const recorder = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (recorder && recorder.state !== 'inactive') {
      recorder.onstop = null;
      recorder.onerror = null;
      try { recorder.stop(); } catch { /* The recorder may already have stopped. */ }
    }
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    const context = audioContextRef.current;
    audioContextRef.current = null;
    analyserRef.current = null;
    if (context && context.state !== 'closed') void context.close();
    audioChunksRef.current = [];
    speechStartedAtRef.current = null;
    silenceStartedAtRef.current = null;
  }

  function stopVoiceSession(showToast = true) {
    voiceSessionActiveRef.current = false;
    voiceBusyRef.current = false;
    releaseVoiceResources();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setVoiceSessionActive(false);
    setVoiceStatus('idle');
    if (showToast) toast('Voice conversation ended.', 'info');
  }

  useEffect(() => () => {
    voiceSessionActiveRef.current = false;
    voiceBusyRef.current = false;
    releaseVoiceResources();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  }, []);

  async function selectConversation(id: number) {
    if (voiceSessionActiveRef.current) stopVoiceSession(false);
    setHistoryOpen(false);
    setVoiceMode(false);
    conversationIdRef.current = id;
    setConversationId(id);
    pendingClarificationRef.current = false;
    setPendingClarification(false);
    setWorkflowStatus('');
    setError('');
    try {
      const result = await api.get<any>(`/api/conversations/${id}/messages`);
      setMessages(result.messages || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load conversation.');
    }
  }

  async function createNewConversation() {
    if (voiceSessionActiveRef.current) stopVoiceSession(false);
    setHistoryOpen(false);
    setVoiceMode(true);
    try {
      const result = await api.post<any>('/api/conversations', { title: 'New conversation' });
      const item: Conversation = { id: result.id, title: result.title || 'New conversation' };
      conversationIdRef.current = item.id;
      pendingClarificationRef.current = false;
      setConversations((current) => [item, ...current]);
      setConversationId(item.id);
      setMessages([]);
      setPendingClarification(false);
      setWorkflowStatus('');
      setError('');
      setLastTranscript('');
    } catch (err) {
      toast(err instanceof Error ? err.message : 'Could not start a conversation.', 'error');
    }
  }

  function speakResponse(text: string): Promise<void> {
    return new Promise((resolve) => {
      if (!('speechSynthesis' in window) || !text.trim()) {
        resolve();
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = 'en-US';
      utterance.rate = 1;
      utterance.pitch = 1;
      utterance.onend = () => resolve();
      utterance.onerror = () => resolve();
      window.speechSynthesis.speak(utterance);
    });
  }

  async function submitText(textValue: string, source: MessageSource): Promise<string> {
    const text = textValue.trim();
    if (!text || sendingRef.current) return '';

    sendingRef.current = true;
    setSending(true);
    setError('');
    const optimistic: Message = { id: Date.now(), role: 'user', content: text };
    setMessages((current) => [...current, optimistic]);

    try {
      let activeConversation = conversationIdRef.current;
      if (!activeConversation) {
        const created = await api.post<any>('/api/conversations', { title: text.slice(0, 72) });
        activeConversation = created.id;
        conversationIdRef.current = activeConversation;
        setConversationId(activeConversation);
        setConversations((current) => [
          { id: created.id, title: created.title || text.slice(0, 72) },
          ...current,
        ]);
      }

      const result: any = pendingClarificationRef.current
        ? await api.post<any>(`/api/orchestrator/conversations/${activeConversation}/resume`, { response: text })
        : await api.post<any>('/api/orchestrator/run', { text, conversation_id: activeConversation });

      const needsClarification = result.status === 'needs_clarification';
      pendingClarificationRef.current = needsClarification;
      setPendingClarification(needsClarification);
      setWorkflowStatus(result.status || 'completed');

      const history = await api.get<any>(`/api/conversations/${activeConversation}/messages`);
      setMessages(history.messages || []);
      setConversations((current) => current.map((item) =>
        item.id === activeConversation && item.title === 'New conversation'
          ? { ...item, title: text.slice(0, 72) }
          : item,
      ));

      let responseText = result.response || result.question || '';
      if (result.status === 'paused_for_approval') {
        responseText ||= 'I have prepared that action. Please review it in your approvals inbox.';
        toast('This action is waiting in your approvals inbox.', 'info');
      }

      if (source === 'voice' && voiceSessionActiveRef.current && responseText) {
        setVoiceStatus('speaking');
        await speakResponse(responseText);
      } else if (source === 'text' && speechEnabledRef.current && responseText) {
        void speakResponse(responseText);
      }
      return responseText;
    } catch (err) {
      const message = err instanceof Error ? err.message : 'The request could not be completed.';
      setError(message);
      setMessages((current) => current.filter((item) => item.id !== optimistic.id));
      if (source === 'text') setDraft(text);
      else toast(message, 'error');
      return '';
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  }

  async function sendMessage(event?: FormEvent) {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || sendingRef.current) return;
    setDraft('');
    await submitText(text, 'text');
  }

  async function handleVoiceRecording(blob: Blob, mimeType: string) {
    try {
      setVoiceStatus('transcribing');
      const form = new FormData();
      const extension = mimeType.includes('mp4') ? 'mp4' : mimeType.includes('ogg') ? 'ogg' : 'webm';
      form.append('audio', blob, `daykeeper-voice.${extension}`);
      const result = await api.upload<{ transcript: string; model?: string }>('/api/voice/transcribe', form, false);
      const transcript = result.transcript?.trim();
      if (!transcript) return;
      setLastTranscript(transcript);
      setVoiceStatus('thinking');
      await submitText(transcript, 'voice');
    } catch (err) {
      toast(err instanceof Error ? err.message : 'Voice transcription failed.', 'error');
    } finally {
      voiceBusyRef.current = false;
      if (voiceSessionActiveRef.current) setVoiceStatus('listening');
    }
  }

  function monitorVoiceActivity() {
    if (!voiceSessionActiveRef.current) return;
    const analyser = analyserRef.current;
    const stream = mediaStreamRef.current;
    if (!analyser || !stream) return;

    if (!voiceBusyRef.current) {
      const samples = new Uint8Array(analyser.fftSize);
      analyser.getByteTimeDomainData(samples);
      let sumSquares = 0;
      for (const sample of samples) {
        const normalized = (sample - 128) / 128;
        sumSquares += normalized * normalized;
      }
      const rms = Math.sqrt(sumSquares / samples.length);
      const now = performance.now();
      const recorder = mediaRecorderRef.current;

      if (rms >= VOICE_THRESHOLD) {
        silenceStartedAtRef.current = null;
        if (!recorder) {
          speechStartedAtRef.current = now;
          audioChunksRef.current = [];
          try {
            const supportedTypes = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];
            const mimeType = supportedTypes.find((type) => MediaRecorder.isTypeSupported(type));
            const nextRecorder = mimeType
              ? new MediaRecorder(stream, { mimeType })
              : new MediaRecorder(stream);
            mediaRecorderRef.current = nextRecorder;
            nextRecorder.ondataavailable = (event: BlobEvent) => {
              if (event.data.size > 0) audioChunksRef.current.push(event.data);
            };
            nextRecorder.onerror = () => {
              mediaRecorderRef.current = null;
              voiceBusyRef.current = false;
              toast('The browser could not record this voice turn. Check the microphone device.', 'error');
            };
            nextRecorder.onstop = () => {
              const actualType = nextRecorder.mimeType || mimeType || 'audio/webm';
              const blob = new Blob(audioChunksRef.current, { type: actualType });
              audioChunksRef.current = [];
              mediaRecorderRef.current = null;
              speechStartedAtRef.current = null;
              silenceStartedAtRef.current = null;
              if (!voiceSessionActiveRef.current) {
                voiceBusyRef.current = false;
                return;
              }
              if (blob.size < 1800) {
                voiceBusyRef.current = false;
                setVoiceStatus('listening');
                return;
              }
              void handleVoiceRecording(blob, actualType);
            };
            nextRecorder.start();
          } catch (err) {
            mediaRecorderRef.current = null;
            speechStartedAtRef.current = null;
            toast(err instanceof Error ? err.message : 'Could not start recording.', 'error');
          }
        }
      } else if (recorder && recorder.state === 'recording') {
        if (silenceStartedAtRef.current === null) silenceStartedAtRef.current = now;
        const speechDuration = now - (speechStartedAtRef.current ?? now);
        const silenceDuration = now - silenceStartedAtRef.current;
        if (silenceDuration >= SILENCE_END_MS && speechDuration >= MIN_SPEECH_MS) {
          voiceBusyRef.current = true;
          setVoiceStatus('transcribing');
          try { recorder.stop(); } catch { voiceBusyRef.current = false; }
        }
      }
    }

    animationFrameRef.current = requestAnimationFrame(() => monitorVoiceActivity());
  }

  async function startVoiceSession() {
    if (voiceSessionActiveRef.current) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      toast('This browser does not support microphone recording. Use a recent version of Chrome or Edge.', 'error');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const AudioContextClass = window.AudioContext;
      const audioContext = new AudioContextClass();
      await audioContext.resume();
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 2048;
      source.connect(analyser);

      mediaStreamRef.current = stream;
      audioContextRef.current = audioContext;
      analyserRef.current = analyser;
      voiceSessionActiveRef.current = true;
      voiceBusyRef.current = false;
      setVoiceSessionActive(true);
      setVoiceStatus('listening');
      setLastTranscript('');
      setError('');
      toast('Voice conversation started. Speak naturally; pause when you finish a thought.', 'success');
      animationFrameRef.current = requestAnimationFrame(() => monitorVoiceActivity());
    } catch (err) {
      const name = err instanceof DOMException ? err.name : '';
      const message = name === 'NotAllowedError'
        ? 'Microphone permission is blocked. Allow microphone access for 127.0.0.1 in your browser settings.'
        : name === 'NotFoundError'
          ? 'No microphone was found. Connect or select a microphone.'
          : name === 'NotReadableError'
            ? 'The microphone is busy. Close other apps using it and try again.'
            : err instanceof Error ? err.message : 'Could not start the voice session.';
      toast(message, 'error');
    }
  }

  function statusLabel() {
    if (!voiceSessionActive) return 'Voice session is off';
    if (voiceStatus === 'listening') return 'Listening · speak naturally';
    if (voiceStatus === 'transcribing') return 'Recognizing your speech';
    if (voiceStatus === 'thinking') return 'Daykeeper is thinking';
    if (voiceStatus === 'speaking') return 'Daykeeper is speaking';
    return 'Ready';
  }

  return <>
    <PageHeader
      title="AI Assistant"
      description="Your voice-first personal assistant. Start one session and talk naturally; Daykeeper handles each turn."
      action={<div className="assistant-page-actions"><Button variant={voiceMode ? 'primary' : 'secondary'} onClick={() => setVoiceMode(true)}><Headphones size={15}/> Voice mode</Button><Button variant={!voiceMode ? 'primary' : 'secondary'} onClick={() => { if (voiceSessionActiveRef.current) stopVoiceSession(false); setVoiceMode(false); }}><MessageSquare size={15}/> Text chat</Button><Button variant="secondary" className="assistant-history-trigger" onClick={() => setHistoryOpen(true)} aria-label="Open conversation history"><History size={15}/> History{conversations.length > 0 && <span className="assistant-history-count">{conversations.length}</span>}</Button></div>}
    />
    <div className="assistant-layout">
      <section className="chat-panel panel">
        <div className="chat-topline">
          <div className="assistant-identity"><div className="assistant-avatar"><Sparkles size={19}/></div><div><strong>Daykeeper</strong><span>Voice-first personal AI assistant</span></div></div>
          <div className="chat-tools"><Badge tone={voiceSessionActive ? voiceStatus === 'speaking' ? 'blue' : 'green' : workflowStatus === 'paused_for_approval' ? 'amber' : 'neutral'}>{voiceSessionActive ? voiceStatus : workflowStatus ? workflowStatus.replaceAll('_', ' ') : 'Ready'}</Badge><button className={`icon-button ${speechEnabled ? 'selected' : ''}`} onClick={() => setSpeechEnabled((value) => !value)} title="Toggle spoken responses in text chat">{speechEnabled ? <Volume2 size={17}/> : <VolumeX size={17}/>}</button></div>
        </div>

        {voiceMode ? <div className="voice-first-stage">
          <div className={`voice-orb ${voiceSessionActive ? `active ${voiceStatus}` : 'inactive'}`}><div className="voice-orb-inner">{voiceStatus === 'transcribing' || voiceStatus === 'thinking' ? <LoaderCircle size={34} className="spin"/> : voiceStatus === 'speaking' ? <AudioLines size={36}/> : <Mic size={36}/>}</div></div>
          <p className={`voice-session-label ${voiceSessionActive ? 'active' : ''}`}>{statusLabel()}</p>
          <h2>{voiceSessionActive ? 'I’m listening.' : 'Talk to Daykeeper'}</h2>
          <p className="voice-session-description">{voiceSessionActive ? 'Say what you need. Pause naturally when you finish a sentence. I’ll process it, respond aloud, and listen again automatically.' : 'Start a voice conversation once. You won’t need to press Send or restart the microphone after every message.'}</p>
          <div className="voice-session-actions">
            {!voiceSessionActive
              ? <Button onClick={() => void startVoiceSession()} disabled={loading}><Mic size={17}/> Start voice conversation</Button>
              : <Button variant="danger" onClick={() => stopVoiceSession()}><MicOff size={17}/> End voice conversation</Button>}
          </div>
          {voiceSessionActive && <p className="voice-session-hint"><Waves size={14}/> Automatic speech detection · Sends after {SILENCE_END_MS / 1000}s of silence · Spoken replies</p>}
          {lastTranscript && <div className="voice-last-transcript"><span>LAST HEARD</span><p>{lastTranscript}</p></div>}
        </div> : <>
          <div className="chat-messages">
            {!messages.length && <EmptyState icon={<Bot size={28}/>} title="What can I help you with?" description="Ask Daykeeper to manage tasks, set reminders, search saved knowledge or conduct research."/>}
            {messages.map((message) => <div className={`message-row ${message.role}`} key={message.id}><div className={`message-avatar ${message.role}`}>{message.role === 'assistant' ? <Sparkles size={15}/> : 'You'}</div><div className="message-content"><div className="message-bubble">{message.content}</div><div className="message-meta">{message.created_at ? formatDate(message.created_at, { hour: 'numeric', minute: '2-digit' }) : 'Just now'} {message.role === 'assistant' && <button onClick={() => void speakResponse(message.content)} title="Read aloud"><Volume2 size={13}/></button>}</div></div></div>)}
            {sending && <div className="message-row assistant"><div className="message-avatar assistant"><Sparkles size={15}/></div><div className="message-bubble typing"><span/><span/><span/></div></div>}
            <div ref={bottomRef}/>
          </div>
          {error && <div className="chat-error">{error}</div>}
          {pendingClarification && <div className="clarification-banner"><Sparkles size={15}/> Daykeeper needs one more detail. Reply below to resume this workflow.</div>}
          <form className="chat-composer" onSubmit={sendMessage}><textarea value={draft} onChange={(event) => setDraft(event.target.value)} placeholder={pendingClarification ? 'Answer Daykeeper’s question…' : 'Message Daykeeper…'} rows={1} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendMessage(); } }}/><div className="composer-actions"><span className="composer-hint">Enter to send · Shift + Enter for a new line</span><div><Button type="submit" disabled={!draft.trim() || sending}><Send size={16}/> Send</Button></div></div></form>
        </>}
      </section>
    </div>

    {historyOpen && <div className="assistant-history-overlay">
      <button className="assistant-history-backdrop" onClick={() => setHistoryOpen(false)} aria-label="Close conversation history" />
      <aside className="assistant-history-drawer" role="dialog" aria-modal="true" aria-label="Conversation history">
        <div className="assistant-history-drawer-header">
          <div><span className="assistant-history-kicker">YOUR WORKSPACE</span><h2>Conversation history</h2><p>Continue a previous conversation with Daykeeper.</p></div>
          <button className="assistant-history-close" onClick={() => setHistoryOpen(false)} aria-label="Close history"><X size={18}/></button>
        </div>
        <Button onClick={() => void createNewConversation()} className="assistant-history-new"><Plus size={16}/> New conversation</Button>
        <div className="assistant-history-list">
          {loading ? <Loading label="Loading conversations…"/> : conversations.length ? conversations.map((item) => <button key={item.id} className={`assistant-history-item ${conversationId === item.id ? 'active' : ''}`} onClick={() => void selectConversation(item.id)}>
            <span className="assistant-history-item-icon"><MessageSquare size={16}/></span>
            <span className="assistant-history-item-copy"><strong>{item.title || `Conversation ${item.id}`}</strong><small>{item.updated_at ? formatDate(item.updated_at, { dateStyle: 'medium', timeStyle: 'short' }) : item.created_at ? formatDate(item.created_at, { dateStyle: 'medium' }) : `Conversation ${item.id}`}</small></span>
            <span className="assistant-history-item-arrow">↗</span>
          </button>) : <div className="assistant-history-empty"><History size={24}/><strong>No conversations yet</strong><span>Start a voice session and your conversations will appear here.</span></div>}
        </div>
        <div className="assistant-history-drawer-foot"><span className="online-dot"/> Conversation history is stored in your Daykeeper workspace.</div>
      </aside>
    </div>}

    <p className="page-footnote"><AudioLines size={14}/> Voice mode uses browser microphone capture and local silence detection, Groq Whisper transcription, LangGraph orchestration, and spoken browser playback. No separate Send action is required during a voice session.</p>
  </>;
}
