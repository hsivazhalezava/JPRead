import type { Draft, GradeReport } from '../../api/types';

/** Words that counted against a limit the draft was over, and are not in the next draft's text.
 *  Reports stored before `words_above` existed cannot tell, so nothing is claimed for them. */
const removedWords = (grade: GradeReport, next: GradeReport): string[] => {
  if (!grade.words_above || !next.words_above) return [];
  const reasons = new Set(grade.offending_words.map((w) => w.reason));
  const kept = new Set(next.words_above.map((w) => w.word));
  return grade.words_above
    .filter((w) => reasons.has(w.steps === 1 ? 'next_level_over_limit' : 'two_or_more_above'))
    .filter((w) => !w.topic && !kept.has(w.word))
    .map((w) => `Word ${w.word} (${w.level})`);
};

/** Problems of a draft that the next draft no longer has. A check that the next draft did not
 *  get says nothing, so its problems are left out. */
export const fixedInNext = (draft: Draft, next: Draft): string[] => {
  const fixed: string[] = [];
  if (draft.facts && next.facts) {
    const { numbers, names } = next.facts;
    fixed.push(
      ...draft.facts.numbers.filter((n) => !numbers.includes(n)).map((n) => `Number ${n}`),
    );
    fixed.push(...draft.facts.names.filter((n) => !names.includes(n)).map((n) => `Name ${n}`));
  }
  if (draft.grade && next.grade) {
    fixed.push(...removedWords(draft.grade, next.grade));
    const tooManyUnlisted = (g: GradeReport) =>
      Math.round(g.unlisted_share * 100) > Math.round(g.max_unlisted_share * 100);
    if (tooManyUnlisted(draft.grade) && !tooManyUnlisted(next.grade)) {
      fixed.push('Too many words outside the JLPT lists');
    }
    if (next.grade.stage === 'llm') {
      const patterns = next.grade.offending_grammar.map((g) => g.pattern);
      fixed.push(
        ...draft.grade.offending_grammar
          .filter((g) => !patterns.includes(g.pattern))
          .map((g) => `Grammar ${g.pattern} (${g.level})`),
      );
    }
  }
  if (draft.fidelity && next.fidelity) {
    const quotes = next.fidelity.issues.map((i) => i.draft_quote + i.source_quote);
    fixed.push(
      ...draft.fidelity.issues
        .filter((i) => !quotes.includes(i.draft_quote + i.source_quote))
        .map((i) => `Meaning (${i.kind}): ${i.draft_quote || i.source_quote}`),
    );
  }
  return fixed;
};
