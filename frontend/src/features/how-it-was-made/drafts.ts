import type {
  Draft,
  FactReport,
  FidelityIssue,
  FidelityReport,
  GradeReport,
} from '../../api/types';

export interface DraftResult {
  text: string;
  tone: 'ok' | 'bad' | 'neutral';
}

/** Words that counted against a limit the draft was over, and are not in the next draft's text.
 *  Reports stored before `words_above` existed cannot tell, so nothing is claimed for them. */
const removedWords = (grade: GradeReport, next: GradeReport): string[] => {
  if (!grade.words_above || !next.words_above) return [];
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

/** The result of a draft in a few words, for its tab. */
export const draftResult = ({ facts, grade, fidelity, chosen }: Draft): DraftResult => {
  const failed = [
    facts?.passed === false && 'facts',
    grade?.passed === false && 'level',
    fidelity?.passed === false && 'fidelity',
  ].filter((name) => name !== false);
  if (failed.length > 0) {
    return { text: `${failed.join(', ')} failed${chosen ? ', used' : ''}`, tone: 'bad' };
  }
  if (chosen) return { text: 'passed', tone: 'ok' };
  return { text: facts || grade ? 'not fully checked' : 'not checked', tone: 'neutral' };
};
