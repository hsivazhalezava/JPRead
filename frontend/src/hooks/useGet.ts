import { useEffect, useState } from 'react';
import { errorText, get } from '../api/client';

/** The last answer of the API, and the path it was requested from. */
interface Result<T> {
  path: string | null;
  data: T | null;
  error: string | null;
}

export interface GetState<T> {
  data: T | null;
  error: string | null;
  /** The first answer for this path has not arrived yet. */
  loading: boolean;
  /** Request the same path again. The data stays until the new answer arrives, and also if the
   *  request fails. */
  reload: () => void;
  /** Replace the data without a request, for example with what a POST returned. */
  setData: (data: T) => void;
}

/**
 * When the path changes, for example from one lesson to another, the stored result still belongs to
 * the previous path until the new answer arrives. This returns an empty result then, so that the
 * previous lesson is not shown as the new one.
 */
const resultFor = <T>(path: string | null, result: Result<T>): Result<T> => {
  if (result.path === path) return result;
  return { path, data: null, error: null };
};

/**
 * Loads data from the API when a component appears, and again when the path changes.
 *
 * @param path Path in the API, such as `/lessons/today`. Pass null if the data is not needed now:
 *   then no request is sent. Hooks cannot be called inside an `if`, so this is how to skip one.
 */
export const useGet = <T>(path: string | null): GetState<T> => {
  const [version, setVersion] = useState(0);
  const [result, setResult] = useState<Result<T>>({ path: null, data: null, error: null });

  useEffect(() => {
    if (path === null) return;
    const abort = new AbortController();
    get<T>(path, abort.signal).then(
      (data) => {
        if (abort.signal.aborted) return;
        setResult({ path, data, error: null });
      },
      (error: unknown) => {
        if (abort.signal.aborted) return;
        setResult((old) => ({ ...resultFor(path, old), error: errorText(error) }));
      },
    );
    return () => abort.abort();
  }, [path, version]);

  const { data, error } = resultFor(path, result);
  return {
    data,
    error,
    loading: path !== null && result.path !== path,
    reload: () => setVersion((v) => v + 1),
    setData: (data) => setResult({ path, data, error: null }),
  };
};
