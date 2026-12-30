export type Task = { id: number; title: string; description?: string | null; due_at?: string | null; priority: string; category?: string | null; status: string; progress: number; created_at?: string; completed_at?: string | null };
export type Reminder = { id: number; title: string; message?: string | null; due_at: string; timezone: string; recurrence_rule?: string | null; status: string; channel: string; category: string; created_at?: string; sent_at?: string | null };
export type Schedule = { id: number; task_id: number; planned_start: string; planned_end: string; status: string };
export type Approval = { id: number; title: string; description?: string; status: string; action_type: string; resource_type?: string; resource_id?: string; payload?: Record<string, unknown>; requested_at?: string; conversation_id?: number | null };
export type Job = { id: number; query: string; status: string; stage?: string | null; source_count?: number; created_at?: string; error?: string | null };

export const isOpen = (t: Task) => !['completed', 'cancelled'].includes(t.status);
export const isPending = (a: Approval) => ['pending', 'edit_requested'].includes(a.status);
const RANK: Record<string, number> = { high: 0, medium: 1, low: 2 };
export const byPriority = (a: Task, b: Task) => (RANK[a.priority] ?? 1) - (RANK[b.priority] ?? 1) || (a.due_at || '9999').localeCompare(b.due_at || '9999');
