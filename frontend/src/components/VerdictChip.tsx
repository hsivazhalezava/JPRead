import { Chip, type ChipTone } from './Chip';

export type Verdict = 'passed' | 'failed' | 'checking' | 'waiting' | 'stopped' | 'none';

const VERDICTS: Record<Verdict, { name: string; tone: ChipTone }> = {
  passed: { name: '✓ Passed', tone: 'ok' },
  failed: { name: '✗ Failed', tone: 'bad' },
  checking: { name: '… Checking', tone: 'neutral' },
  waiting: { name: 'Waiting', tone: 'quiet' },
  stopped: { name: '■ Stopped here', tone: 'neutral' },
  none: { name: '– Not checked', tone: 'quiet' },
};

/** What a check of a draft said. Null if it has no report. */
export const reportVerdict = (report: { passed: boolean } | null): Verdict => {
  if (!report) return 'none';
  return report.passed ? 'passed' : 'failed';
};

interface VerdictChipProps {
  verdict: Verdict;
}

export const VerdictChip = ({ verdict }: VerdictChipProps) => {
  return <Chip tone={VERDICTS[verdict].tone}>{VERDICTS[verdict].name}</Chip>;
};
