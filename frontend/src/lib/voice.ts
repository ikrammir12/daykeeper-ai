import { useRef, useState } from 'react';
import { api } from './api';
import { useToast } from './toast';

export type VoiceSettings = { deviceId: string; playback: boolean; language: string; noiseSuppression: boolean; volume: number };
const KEY = 'daykeeper.voice';
export const DEFAULT_VOICE: VoiceSettings = { deviceId: '', playback: true, language: 'en', noiseSuppression: true, volume: 1 };

export function readVoiceSettings(): VoiceSettings {
  try { return { ...DEFAULT_VOICE, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; } catch { return DEFAULT_VOICE; }
}
export function saveVoiceSettings(value: VoiceSettings) { localStorage.setItem(KEY, JSON.stringify(value)); }
export function audioConstraints(): MediaTrackConstraints {
  const s = readVoiceSettings();
  return { echoCancellation: true, autoGainControl: true, noiseSuppression: s.noiseSuppression, ...(s.deviceId ? { deviceId: { ideal: s.deviceId } } : {}) };
}

/** Tap once to record a single phrase, tap again to transcribe it. */
export function useDictation(onText: (text: string) => unknown) {
  const toast = useToast();
  const recorder = useRef<MediaRecorder | null>(null);
  const [recording, setRecording] = useState(false);
  async function toggle() {
    if (recorder.current) { recorder.current.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints() });
      const next = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      next.ondataavailable = e => chunks.push(e.data);
      next.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        recorder.current = null;
        setRecording(false);
        const form = new FormData();
        form.append('audio', new Blob(chunks, { type: next.mimeType }), `phrase.${next.mimeType.includes('mp4') ? 'mp4' : 'webm'}`);
        form.append('language', readVoiceSettings().language);
        try { await onText((await api.upload<{ transcript: string }>('/api/voice/transcribe', form, false)).transcript.trim()); }
        catch (err) { toast(err instanceof Error ? err.message : 'Transcription failed.', 'error'); }
      };
      recorder.current = next;
      next.start();
      setRecording(true);
    } catch { toast('Allow microphone access to record.', 'error'); }
  }
  return { recording, toggle };
}
