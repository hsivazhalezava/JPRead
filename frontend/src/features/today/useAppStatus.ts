import { useEffect, useEffectEvent } from 'react';
import { apiPaths } from '../../api/paths';
import type { AppStatus } from '../../api/types';
import { useGet, type GetState } from '../../hooks/useGet';

const POLL_MS = 3000;

/** Whether the server is fetching, or about to fetch, what it can get by itself. */
const isDownloading = ({ setup }: AppStatus): boolean => {
  const inProgress = setup.state === 'idle' || setup.state === 'running';
  return inProgress && setup.missing.some((item) => item !== 'word_list');
};

/** The app's status, checked again and again while the first downloads run. */
export const useAppStatus = (): GetState<AppStatus> => {
  const status = useGet<AppStatus>(apiPaths.status);
  const downloading = status.data !== null && isDownloading(status.data);
  const check = useEffectEvent(status.reload);

  useEffect(() => {
    if (!downloading) return;
    const timer = window.setInterval(() => check(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [downloading]);

  return status;
};
