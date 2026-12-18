import { useCallback, useEffect, useState } from 'react';
import { errorText, get } from '../api/client';

interface Result<T> {
  path: string;
  data: T | null;
  error: string | null;
}

export interface GetState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  /** Fetch again. The old data stays until new data arrives, also beside an error. */
  reload: () => void;
  /** Replace the data with what another request returned. */
  setData: (data: T) => void;
}

export const useGet = <T>(path: string): GetState<T> => {
  const [version, setVersion] = useState(0);
  const [result, setResult] = useState<Result<T> | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    get<T>(path, abort.signal).then(
      (data) => {
        if (!abort.signal.aborted) setResult({ path, data, error: null });
      },
      (error: unknown) => {
        if (abort.signal.aborted) return;
        setResult((old) => ({
          path,
          data: old?.path === path ? old.data : null,
          error: errorText(error),
        }));
      },
    );
    return () => abort.abort();
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const setData = useCallback((data: T) => setResult({ path, data, error: null }), [path]);
  const current = result?.path === path ? result : null; // not the answer for an older path
  return {
    data: current?.data ?? null,
    error: current?.error ?? null,
    loading: current === null,
    reload,
    setData,
  };
};
