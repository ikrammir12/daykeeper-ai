import type { CSSProperties, FormEvent } from 'react';
import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api, formatDay } from '../lib/api';
import { audioConstraints, readVoiceSettings } from '../lib/voice';
import { useToast } from '../lib/toast';
import Shell from '../components/Shell';
import Orb from '../components/Orb';
import { Icon } from '../components/ui';

type Conversation = { id: number; title: string; created_at?: string; updated_at?: string };
type Message = { id: number; role: 'user' | 'assistant'; content: string; created_at?: string };
type VoiceStatus = 'idle' | 'listening' | 'transcribing' | 'thinking' | 'speaking' | 'paused';
type AssistantActivityItem = { id: number; title: string; message: string; is_read?: boolean; created_at?: string };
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
  const [showAll, setShowAll] = useState(false);
  const [voiceSessionActive, setVoiceSessionActive] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus>('idle');
  const [lastTranscript, setLastTranscript] = useState('');
  const [lastAssistantResponse, setLastAssistantResponse] = useState('');
  const [activityItems, setActivityItems] = useState<AssistantActivityItem[]>([]);
  const [level, setLevel] = useState(1);
  const levelAtRef = useRef(0);

  const bottomRef = useRef<HTMLDivElement>(null);
  const conversationIdRef = useRef<number | null>(null);
  const pendingClarificationRef = useRef(false);
  const sendingRef = useRef(false);
  const speechEnabledRef = useRef(readVoiceSettings().playback);
  const voiceSessionActiveRef = useRef(false);
  const voicePausedRef = useRef(false);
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
  useEffect(() => {
    api.get<{ interaction_mode: string }>('/api/preferences').then(p => { if (p.interaction_mode === 'text') setVoiceMode(false); }).catch(() => undefined);
    const prompt = searchParams.get('prompt');
    if (prompt) { setDraft(prompt); setVoiceMode(false); }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      const activity = api.get<any>('/api/notifications?limit=4').then((result) => {
        if (active) setActivityItems(result.notifications || []);
      }).catch(() => {
        if (active) setActivityItems([]);
      });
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
          if (active) {
            const loadedMessages: Message[] = history.messages || [];
            setMessages(loadedMessages);
            const lastAssistant = [...loadedMessages].reverse().find((item) => item.role === 'assistant');
            setLastAssistantResponse(lastAssistant?.content || '');
            const lastUser = [...loadedMessages].reverse().find((item) => item.role === 'user');
            setLastTranscript(lastUser?.content || '');
          }
        } else {
          conversationIdRef.current = null;
          setConversationId(null);
          setMessages([]);
          setLastTranscript('');
          setLastAssistantResponse('');
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Could not connect to Daykeeper.');
      } finally {
        await Promise.allSettled([activity]);
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [requestedConversationId]);

  useEffect(() => { bottomRef.current?.scrollIntoView({ block: 'nearest' }); }, [messages, sending]);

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
    voicePausedRef.current = false;
    voiceBusyRef.current = false;
    releaseVoiceResources();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setVoiceSessionActive(false);
    setVoiceStatus('idle');
    if (showToast) toast('Voice conversation ended.', 'info');
  }

  useEffect(() => () => {
    voiceSessionActiveRef.current = false;
    voicePausedRef.current = false;
    voiceBusyRef.current = false;
    releaseVoiceResources();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  }, []);

  async function selectConversation(id: number) {
    if (voiceSessionActiveRef.current) stopVoiceSession(false);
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
      setLastAssistantResponse('');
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
      const settings = readVoiceSettings();
      if (!settings.playback) { resolve(); return; }
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = settings.language === 'ur' ? 'ur-PK' : 'en-US';
      utterance.volume = settings.volume;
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
      if (responseText) setLastAssistantResponse(responseText);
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
      form.append('language', readVoiceSettings().language);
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
    if (voicePausedRef.current) {
      animationFrameRef.current = requestAnimationFrame(() => monitorVoiceActivity());
      return;
    }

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
      if (now - levelAtRef.current > 90) {
        levelAtRef.current = now;
        setLevel(Math.min(1.8, 0.35 + rms * 18));
      }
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
              if (!voiceSessionActiveRef.current || voicePausedRef.current) {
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
        audio: audioConstraints(),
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
      voicePausedRef.current = false;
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
        ? 'Microphone permission is blocked. Allow microphone access for this site in your browser settings.'
        : name === 'NotFoundError'
          ? 'No microphone was found. Connect or select a microphone.'
          : name === 'NotReadableError'
            ? 'The microphone is busy. Close other apps using it and try again.'
            : err instanceof Error ? err.message : 'Could not start the voice session.';
      toast(message, 'error');
    }
  }

  function toggleVoicePause() {
    if (!voiceSessionActiveRef.current) return;
    const nextPaused = !voicePausedRef.current;
    voicePausedRef.current = nextPaused;
    if (nextPaused) {
      const recorder = mediaRecorderRef.current;
      if (recorder && recorder.state === 'recording') {
        audioChunksRef.current = [];
        try { recorder.stop(); } catch { /* The recorder may already be stopping. */ }
      }
      mediaStreamRef.current?.getAudioTracks().forEach((track) => { track.enabled = false; });
      voiceBusyRef.current = false;
      setVoiceStatus('paused');
      toast('Voice session paused. Daykeeper is not listening.', 'info');
    } else {
      mediaStreamRef.current?.getAudioTracks().forEach((track) => { track.enabled = true; });
      setVoiceStatus('listening');
      toast('Voice session resumed. I’m listening.', 'success');
    }
  }

  const state = !voiceSessionActive ? (sending ? 'thinking' : 'idle') : voiceStatus === 'transcribing' ? 'thinking' : voiceStatus;
  const [label, hint] = {
    idle: ['IDLE', 'Waiting for you. Tap the microphone to begin.'],
    listening: ['LISTENING', 'I’m listening to you...'],
    thinking: ['THINKING', 'Working through your request...'],
    speaking: ['SPEAKING', 'Daykeeper is responding...'],
    paused: ['PAUSED', 'Voice session paused. Resume when you’re ready.'],
  }[state];
  const shown = showAll ? conversations : conversations.slice(0, 4);
  const bars = (flip: boolean) => <div className="bars" aria-hidden="true">{Array.from({ length: 22 }, (_, i) => {
    const n = flip ? 21 - i : i;
    return <i key={i} style={{ height: 6 + Math.floor(34 * Math.abs(Math.sin(n * 0.9) * Math.sin(n * 0.33 + 1))), animationDelay: `-${n * 0.11}s` }} />;
  })}</div>;

  return <Shell title="Voice Assistant" state={state} style={{ '--lvl': state === 'listening' ? level : 1 } as CSSProperties}>
    <main>
      <Orb />
      <h1>Hello, I’m Daykeeper.</h1>
      <p className="sub">Your personal AI workspace. What would you like to accomplish today?</p>
      <div className="mr">
        {bars(false)}
        <button className="mic" disabled={loading} aria-label={!voiceSessionActive ? 'Start voice conversation' : voiceStatus === 'paused' ? 'Resume listening' : 'Pause listening'}
          onClick={() => voiceSessionActive ? toggleVoicePause() : void startVoiceSession()}>
          <Icon name={voiceStatus === 'paused' ? 'pause' : 'mic'} size={32} />
        </button>
        {bars(true)}
      </div>
      <div role="status"><p className="status">{label}</p><p className="hint">{hint}</p></div>
      {error && <p className="err">{error}</p>}
      {pendingClarification && <p className="hint">Daykeeper needs one more detail. Answer by voice or text.</p>}
      {workflowStatus === 'paused_for_approval' && <p className="hint">This action is waiting for you. <Link to="/approvals">Review it in Approvals</Link></p>}
      <div className="tr">
        <em>YOU</em><p>{lastTranscript ? `“${lastTranscript}”` : 'Your request will appear here.'}</p>
        <em>DAYKEEPER</em><p style={{ color: '#C9C2FF' }}>{lastAssistantResponse || 'My reply will appear here.'}</p>
      </div>
      {!voiceMode && <>
        <div className="history md">{messages.map(m => <p key={m.id}><strong>{m.role === 'user' ? 'You' : 'Daykeeper'}:</strong> {m.content}</p>)}<div ref={bottomRef} /></div>
        <form className="composer" onSubmit={event => { setLastTranscript(draft); void sendMessage(event); }}>
          <input className="inp" aria-label="Message Daykeeper" placeholder={pendingClarification ? 'Answer Daykeeper’s question…' : 'Message Daykeeper…'} value={draft} onChange={e => setDraft(e.target.value)} />
          <button className="btn yes" disabled={!draft.trim() || sending}>Send</button>
        </form>
      </>}
      <div className="ctl">
        <div className="rail">
          {([['idle', 'Idle', 'idle'], ['listening', 'Listening', 'voice'], ['thinking', 'Thinking', 'dots'], ['speaking', 'Speaking', 'wave'], ['paused', 'Paused', 'pause']] as const).map(([key, name, icon]) =>
            <span key={key} className="st" aria-current={state === key}><Icon name={icon} size={16} />{name}</span>)}
        </div>
        <button className="end" disabled={!voiceSessionActive} onClick={() => stopVoiceSession()}><Icon name="close" size={14} />End Conversation</button>
        <button className="btn" onClick={() => { if (voiceSessionActive) stopVoiceSession(false); setVoiceMode(v => !v); }}>{voiceMode ? 'Type instead' : 'Hide typing'}</button>
      </div>
    </main>
    <aside aria-label="Context">
      <div className="legend"><h2>RECENT CONTEXT</h2><button className="btn" onClick={() => void createNewConversation()}>New</button></div>
      <ul className="scroll">
        {shown.map(c => <li key={c.id}><b style={{ background: c.id === conversationId ? '#22D3EE' : '#818CF8' }} /><button className="link" onClick={() => void selectConversation(c.id)}><p>{c.title || `Conversation ${c.id}`}</p><small>{c.id === conversationId ? 'Current conversation' : formatDay(c.updated_at || c.created_at)}</small></button></li>)}
      </ul>
      {conversations.length > 4 && <button className="btn" onClick={() => setShowAll(v => !v)}>{showAll ? 'Show fewer' : `All ${conversations.length} conversations`}</button>}
      <h2 style={{ marginTop: 18 }}>ASSISTANT ACTIVITY</h2>
      <ul>
        <li><b style={{ background: '#22D3EE' }} /><div><p>{label === 'IDLE' ? 'Ready when you are' : hint}</p><small>Now</small></div></li>
        {activityItems.slice(0, 4).map(a => <li key={a.id}><b style={{ background: a.is_read ? '#818CF8' : '#FBBF24' }} /><div><p>{a.title}</p><small>{a.message}</small></div></li>)}
      </ul>
    </aside>
  </Shell>;
}
