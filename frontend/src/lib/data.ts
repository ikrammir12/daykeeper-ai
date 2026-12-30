import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { useToast } from './toast';

/** Load several endpoints together; a failed one leaves its key undefined. */
export function useData<T extends Record<string, any>>(paths: Record<keyof T, string>) {
  const [data, setData] = useState<Partial<T>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const key = JSON.stringify(paths);
  const reload = useCallback(async () => {
    const entries = Object.entries(JSON.parse(key) as Record<string, string>);
    const results = await Promise.allSettled(entries.map(([, path]) => api.get<any>(path)));
    const next: Record<string, any> = {};
    let failed = '';
    results.forEach((result, i) => {
      if (result.status === 'fulfilled') next[entries[i][0]] = result.value;
      else failed = result.reason?.message || 'Some data could not be loaded.';
    });
    setData(current => ({ ...current, ...next }) as Partial<T>);
    setError(failed);
    setLoading(false);
  }, [key]);
  useEffect(() => { void reload(); }, [reload]);
  return { data, loading, error, reload };
}

/** Run a change, report the outcome, then refresh. */
export function useAction(reload?: () => unknown) {
  const toast = useToast();
  return async (work: () => Promise<unknown>, done?: string) => {
    try {
      await work();
      if (done) toast(done, 'success');
      await reload?.();
      return true;
    } catch (err) {
      toast(err instanceof Error ? err.message : 'That did not work. Try again.', 'error');
      return false;
    }
  };
}
