import { RunStatus, type UnfinishedRun } from '../api/types';

/** Only the daily limit has to reset first. A run paused by the spending limit can resume at any
 *  time, because the learner may have raised that limit in Settings. */
export const mustWaitForReset = (
  status: UnfinishedRun['status'],
  hasLimitReset: boolean,
): boolean => {
  return status === RunStatus.PAUSED_QUOTA && !hasLimitReset;
};
