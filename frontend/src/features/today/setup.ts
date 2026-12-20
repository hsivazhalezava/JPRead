import { Source, type AppStatus, type SetupItem } from '../../api/types';

const ALL: SetupItem[] = ['wikinews', 'scp', 'jmdict', 'word_list'];

/** The archives of the other sources are not needed. */
const NEEDS: Partial<Record<string, SetupItem[]>> = {
  [Source.WIKINEWS]: ['wikinews', 'jmdict', 'word_list'],
  [Source.SCP_JP]: ['scp', 'jmdict', 'word_list'],
  [Source.TADOKU]: [],
  [Source.PASTE]: ['jmdict', 'word_list'],
};

const needsOf = (source: string): SetupItem[] => NEEDS[source] ?? ALL;

/** The data that lessons from these sources need. */
export const neededItems = (sources: string[]): SetupItem[] => {
  return ALL.filter((item) => sources.some((source) => needsOf(source).includes(item)));
};

/** A Tadoku book needs neither the models nor any of the data. */
export const canMake = (status: AppStatus | null, source: string): boolean => {
  if (source === Source.TADOKU) return true;
  if (!status?.llm_ready) return false;
  return needsOf(source).every((item) => !status.setup.missing.includes(item));
};

export type ItemState = 'ready' | 'downloading' | 'waiting' | 'failed' | 'missing';

export const itemState = ({ state, missing }: AppStatus['setup'], item: SetupItem): ItemState => {
  if (!missing.includes(item)) return 'ready';
  if (item === 'word_list') return 'missing'; // never downloaded by the app
  // The server downloads in the order of this list, and an item leaves it when it is done.
  const isCurrent = missing.find((i) => i !== 'word_list') === item;
  if (state === 'running') return isCurrent ? 'downloading' : 'waiting';
  return state === 'failed' && isCurrent ? 'failed' : 'missing';
};
