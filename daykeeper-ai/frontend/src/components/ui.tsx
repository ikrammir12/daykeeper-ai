import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from 'react';
import { AlertCircle, CheckCircle2, Info, LoaderCircle } from 'lucide-react';
import type { ToastKind } from '../lib/toast';

export function PageHeader({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return <div className="page-heading"><div><p className="eyebrow">DAYKEEPER WORKSPACE</p><h1>{title}</h1><p className="page-description">{description}</p></div>{action && <div className="heading-action">{action}</div>}</div>;
}

export function Panel({ title, subtitle, action, children, className = '' }: { title?: string; subtitle?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return <section className={`panel ${className}`}><div className="panel-content">{(title || subtitle || action) && <div className="panel-heading"><div>{title && <h2>{title}</h2>}{subtitle && <p>{subtitle}</p>}</div>{action}</div>}{children}</div></section>;
}

export function Button({ children, variant = 'primary', size = 'md', className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'; size?: 'sm' | 'md' }) {
  return <button className={`button button-${variant} button-${size} ${className}`} {...props}>{children}</button>;
}

export function Input({ label, hint, ...props }: InputHTMLAttributes<HTMLInputElement> & { label?: string; hint?: string }) {
  return <label className="field">{label && <span className="field-label">{label}</span>}<input className="input" {...props} />{hint && <small>{hint}</small>}</label>;
}

export function Textarea({ label, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement> & { label?: string }) {
  return <label className="field">{label && <span className="field-label">{label}</span>}<textarea className="textarea" {...props} /></label>;
}

export function Select({ label, children, ...props }: SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  return <label className="field">{label && <span className="field-label">{label}</span>}<select className="input select" {...props}>{children}</select></label>;
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'green' | 'amber' | 'red' | 'blue' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function EmptyState({ icon, title, description, action }: { icon?: ReactNode; title: string; description: string; action?: ReactNode }) {
  return <div className="empty-state"><div className="empty-icon">{icon}</div><h3>{title}</h3><p>{description}</p>{action}</div>;
}

export function Loading({ label = 'Loading your workspace…' }: { label?: string }) {
  return <div className="loading"><LoaderCircle size={18} className="spin" />{label}</div>;
}

export function InlineError({ message }: { message: string }) {
  return <div className="inline-error"><AlertCircle size={17} />{message}</div>;
}

export function ToastItem({ message, kind, onClose }: { message: string; kind: ToastKind; onClose: () => void }) {
  const Icon = kind === 'success' ? CheckCircle2 : kind === 'error' ? AlertCircle : Info;
  return <div className={`toast toast-${kind}`} role="status"><Icon size={17} /><span>{message}</span><button onClick={onClose} aria-label="Dismiss">×</button></div>;
}

export function FieldRow({ children }: { children: ReactNode }) { return <div className="field-row">{children}</div>; }
