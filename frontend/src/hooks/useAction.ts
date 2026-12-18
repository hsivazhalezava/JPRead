import { useCallback, useState } from 'react';
import { errorText } from '../api/client';

export interface ActionState {
  busy: boolean;
  error: string | null;
  run: (action: () => Promise<void>) => Promise<void>;
}

/** Busy and error state of a button that sends a request. */
export const useAction = (): ActionState => {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, run };
};
