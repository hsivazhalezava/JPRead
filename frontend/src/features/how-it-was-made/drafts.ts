import {
  RunStatus,
  type Draft,
  type FactReport,
  type FidelityIssue,
  type FidelityReport,
  type GradeReport,
  type Making,
} from '../../api/types';
import type { DraftRow } from './making';

/** Words that counted against a limit the draft was over, and are not in the next draft's text. */
const removedWords = (grade: GradeReport, next: GradeReport): string[] => {
  const reasons = new Set(grade.offending_words.map((w) => w.reason));
  const kept = new Set(next.words_above.map((w) => w.word));
  const reasonFor = (steps: number) =>
    steps === 1 ? 'next_level_over_limit' : 'two_or_more_above';
  return grade.words_above
    .filter((w) => reasons.has(reasonFor(w.steps)))
    .filter((w) => !w.topic && !kept.has(w.word))
    .map((w) => `Word ${w.word} (${w.level})`);
};

const tooManyUnlisted = (grade: GradeReport): boolean => {
  return Math.round(grade.unlisted_share * 100) > Math.round(grade.max_unlisted_share * 100);
};

const removedGrammar = (grade: GradeReport, next: GradeReport): string[] => {
  if (next.stage !== 'llm') return []; // the grammar was not checked
  // Within the limit now, but still in the text.
  const left = [...next.offending_grammar, ...next.next_level_grammar];
  const patterns = left.map((g) => g.pattern);
  return grade.offending_grammar
    .filter((g) => !patterns.includes(g.pattern))
    .map((g) => `Grammar ${g.pattern} (${g.level})`);
};

const fixedFacts = (facts: FactReport, next: FactReport): string[] => {
  return [
    ...facts.numbers.filter((n) => !next.numbers.includes(n)).map((n) => `Number ${n}`),
    ...facts.names.filter((n) => !next.names.includes(n)).map((n) => `Name ${n}`),
  ];
};

const fixedLevel = (grade: GradeReport, next: GradeReport): string[] => {
  const fixed = removedWords(grade, next);
  if (tooManyUnlisted(grade) && !tooManyUnlisted(next)) {
    fixed.push('Too many words outside the JLPT lists');
  }
  return [...fixed, ...removedGrammar(grade, next)];
};

const fixedMeaning = (fidelity: FidelityReport, next: FidelityReport): string[] => {
  const quotes = (issue: FidelityIssue) => issue.draft_quote + issue.source_quote;
  const left = next.issues.map(quotes);
  return fidelity.issues
    .filter((i) => !left.includes(quotes(i)))
    .map((i) => `Meaning (${i.kind}): ${i.draft_quote || i.source_quote}`);
};

/** Problems of a draft that the next draft no longer has. A check that the next draft did not
 *  get says nothing, so its problems are left out. */
export const fixedInNext = (draft: Draft, next: Draft): string[] => {
  return [
    ...(draft.facts && next.facts ? fixedFacts(draft.facts, next.facts) : []),
    ...(draft.grade && next.grade ? fixedLevel(draft.grade, next.grade) : []),
    ...(draft.fidelity && next.fidelity ? fixedMeaning(draft.fidelity, next.fidelity) : []),
  ];
};

export interface DraftStatus {
  /** In the graph, which has little room. */
  short: string;
  /** In the tab of the draft. */
  tab: string;
  text: string;
  sign: string;
  tone: 'ok' | 'warn' | 'bad' | 'accent' | 'neutral';
}

const passedAll = ({ facts, grade, fidelity }: Draft): boolean => {
  return [facts, grade, fidelity].every((report) => report?.passed === true);
};

const usedStatus = (draft: Draft): DraftStatus => {
  const used = { short: 'Used', tab: 'used' };
  return passedAll(draft)
    ? { ...used, text: 'Used for the lesson', sign: '✓', tone: 'ok' }
    : {
        ...used,
        text: 'Used: the easiest draft that passed the fidelity check',
        sign: '!',
        tone: 'warn',
      };
};

const failedChecks = ({ facts, grade, fidelity }: Draft): string[] => {
  return [
    ...(facts?.passed === false ? ['facts'] : []),
    ...(grade?.passed === false ? ['level'] : []),
    ...(fidelity?.passed === false ? ['fidelity'] : []),
  ];
};

/** What became of a draft. */
export const draftStatus = ({ draft, steps }: DraftRow): DraftStatus => {
  if (draft?.chosen) return usedStatus(draft);
  if (steps.some((step) => step.state === 'active')) {
    return draft
      ? {
          short: 'Checking',
          tab: 'being checked',
          text: 'Being checked',
          sign: '…',
          tone: 'accent',
        }
      : { short: 'Writing', tab: '', text: 'Being written', sign: '…', tone: 'accent' };
  }
  if (steps.some((step) => step.state === 'stopped')) {
    return { short: 'Stopped', tab: 'stopped', text: 'Stopped here', sign: '■', tone: 'bad' };
  }
  const failed = draft ? failedChecks(draft) : [];
  const notUsed = { short: 'Not used', text: 'Not used' };
  return failed.length > 0
    ? { ...notUsed, tab: `${failed.join(', ')} failed`, sign: '✗', tone: 'bad' }
    : { ...notUsed, tab: 'not used', sign: '–', tone: 'neutral' };
};

/** What to say in place of a draft that was not written. */
export const missingDraft = (number: number, { run, drafts }: Making): string => {
  const used = drafts.find((draft) => draft.chosen);
  if (used) {
    return passedAll(used)
      ? `Draft ${number} not needed: draft ${used.index} passed every check.`
      : `Draft ${number}: not written.`;
  }
  switch (run.status) {
    case RunStatus.READY:
      return `Draft ${number}: nothing is stored.`;
    case RunStatus.RUNNING:
      return number === 1
        ? 'Draft 1: not started yet.'
        : `Draft ${number}: only if draft ${number - 1} fails a check.`;
    default:
      return `Draft ${number}: not reached.`;
  }
};
