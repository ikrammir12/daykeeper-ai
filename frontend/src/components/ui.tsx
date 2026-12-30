import { FormEvent, ReactNode, useEffect, useRef, useState } from 'react';

const PATHS = {
  overview: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z', voice: 'M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4',
  bolt: 'M13 2L4 14h7l-1 8 9-12h-7z', bell: 'M18 9a6 6 0 10-12 0c0 7-3 8-3 8h18s-3-1-3-8M10 21h4',
  book: 'M4 5a2 2 0 012-2h13v15H6a2 2 0 00-2 2zM4 20a2 2 0 002 1h13', search: 'M11 4a7 7 0 100 14 7 7 0 000-14zM20 20l-4-4',
  shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4', gear: 'M12 9a3 3 0 100 6 3 3 0 000-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2',
  mic: 'M12 3a3 3 0 00-3 3v6a3 3 0 006 0V6a3 3 0 00-3-3zM5 11a7 7 0 0014 0M12 18v3', check: 'M5 12l5 5L20 7',
  task: 'M9 11l3 3 8-8M20 12v7a2 2 0 01-2 2H6a2 2 0 01-2-2V7a2 2 0 012-2h9', plus: 'M12 5v14M5 12h14', close: 'M6 6l12 12M18 6L6 18',
  clock: 'M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2', loop: 'M17 2l4 4-4 4M3 11V9a3 3 0 013-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 01-3 3H3',
  target: 'M12 3a9 9 0 100 18 9 9 0 000-18zM12 8a4 4 0 100 8 4 4 0 000-8z', chart: 'M3 17l6-6 4 4 8-9', doc: 'M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5',
  upload: 'M12 16V4M7 9l5-5 5 5M4 16v4h16v-4', note: 'M4 20h4L19 9l-4-4L4 16z', memory: 'M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z',
  chat: 'M4 5h16v11H9l-5 4z', flow: 'M5 4v10a4 4 0 004 4h10M15 14l4 4-4 4', pause: 'M9 6v12M15 6v12', idle: 'M12 5a7 7 0 100 14 7 7 0 000-14z',
  dots: 'M5 12h.01M12 12h.01M19 12h.01', wave: 'M3 12c3-9 6 9 9 0s6 9 9 0', snooze: 'M5 5h6l-6 7h6M14 13h5l-5 6h5', calendar: 'M5 5h14v15H5zM5 10h14M9 3v4M15 3v4',
  trash: 'M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13',
};
export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>;
}
export function Box({ title, children, className = '' }: { title?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={`box ${className}`}>{title && <h2>{title}</h2>}{children}</section>;
}
export function Stat({ label, value, sub, icon }: { label: string; value: ReactNode; sub?: ReactNode; icon: IconName }) {
  return <div className="card"><div><p>{label}</p><strong>{value}</strong><small>{sub}</small></div><span className="chip"><Icon name={icon} /></span></div>;
}
export function Empty({ children }: { children: ReactNode }) { return <p className="empty">{children}</p>; }
export function Bar({ value }: { value: number }) {
  const v = Math.round(Math.max(0, Math.min(100, value)));
  return <span className="bar" role="img" aria-label={`${v}% complete`}><i style={{ width: `${v}%` }} /></span>;
}
export const PRIORITY: Record<string, string> = { high: 'hi', medium: 'md', low: 'lo' };

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return <dialog ref={ref} onClose={onClose} aria-label={title}><div className="dlg">
    <div className="legend"><h2>{title.toUpperCase()}</h2><button className="btn" onClick={onClose}>Close</button></div>
    {children}
  </div></dialog>;
}

export type Field = { name: string; label: string; type?: string; value?: string; required?: boolean; options?: [string, string][] };
export type FormSpec = { title: string; submit: string; fields: Field[]; onSubmit: (values: Record<string, string>) => Promise<boolean>; extra?: ReactNode };

export function FormDialog({ spec, onClose }: { spec: FormSpec; onClose: () => void }) {
  const [values, setValues] = useState<Record<string, string>>(() => Object.fromEntries(spec.fields.map(f => [f.name, f.value ?? f.options?.[0]?.[0] ?? ''])));
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    if (await spec.onSubmit(values)) onClose(); else setBusy(false);
  }
  return <Modal title={spec.title} onClose={onClose}>
    <form className="dlg" onSubmit={submit}>
      {spec.fields.map(f => {
        const props = { value: values[f.name], required: f.required, onChange: (e: { target: { value: string } }) => setValues(v => ({ ...v, [f.name]: e.target.value })) };
        return <label key={f.name}>{f.label}
          {f.options ? <select {...props}>{f.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
            : f.type === 'textarea' ? <textarea rows={5} {...props} />
            : <input type={f.type || 'text'} {...props} />}
        </label>;
      })}
      <div className="row-btns">{spec.extra}<button className="btn yes" disabled={busy}>{spec.submit}</button></div>
    </form>
  </Modal>;
}
