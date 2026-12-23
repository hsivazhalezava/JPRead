import { useEffect, useState } from 'react';

/** The longest a timer can wait, 24.8 days. A monthly limit can take longer to reset. */
const MAX_WAIT_MS = 2 ** 31 - 1;

/** Whether a moment has passed, updated when it does. True if there is none. */
export const useHasPassed = (moment: string | null): boolean => {
  const [now, setNow] = useState(() => Date.now());
  const left = moment === null ? 0 : new Date(moment).getTime() - now;
  useEffect(() => {
    if (left <= 0) return;
    const timer = window.setTimeout(() => setNow(Date.now()), Math.min(left, MAX_WAIT_MS));
    return () => window.clearTimeout(timer);
  }, [left]);
  return left <= 0;
};
