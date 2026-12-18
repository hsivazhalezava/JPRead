import { useEffect, useState } from 'react';

/** Whether a moment has passed, updated when it does. True if there is none. */
export const useHasPassed = (moment: string | null): boolean => {
  const [now, setNow] = useState(() => Date.now());
  const left = moment === null ? 0 : new Date(moment).getTime() - now;
  useEffect(() => {
    if (left <= 0) return;
    const timer = window.setTimeout(() => setNow(Date.now()), left);
    return () => window.clearTimeout(timer);
  }, [left]);
  return left <= 0;
};
