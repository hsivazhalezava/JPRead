import type { GrammarNote, Sentence, Token } from '../../api/types';

export interface MarkedToken {
  token: Token;
  /** In the sentence, from 0. */
  position: number;
}

/** Words side by side that belong to the same grammar notes, or to none. */
export interface TokenRun {
  notes: GrammarNote[];
  tokens: MarkedToken[];
}

type Text = Pick<Sentence, 'ja' | 'tokens'>;

const same = <T>(a: T[], b: T[]): boolean => {
  return a.length === b.length && a.every((item, i) => item === b[i]);
};

const runsOf = <T extends { phrase: string }>({ ja, tokens }: Text, items: T[]) => {
  const places = items
    .filter(({ phrase }) => phrase !== '')
    .map((item) => ({ item, start: ja.indexOf(item.phrase) }))
    .filter(({ start }) => start >= 0);

  const runs: { items: T[]; tokens: MarkedToken[] }[] = [];
  let start = 0;
  tokens.forEach((token, position) => {
    const end = start + token.surface.length;
    const here = places
      .filter((place) => place.start < end && start < place.start + place.item.phrase.length)
      .map((place) => place.item);
    const last = runs.at(-1);
    if (last && same(last.items, here)) last.tokens.push({ token, position });
    else runs.push({ items: here, tokens: [{ token, position }] });
    start = end;
  });
  return runs;
};

/**
 * The words of a sentence, grouped by the notes whose phrase they are in. A phrase that is there
 * twice counts once, at its first place. A word that is only partly in a phrase is in it.
 */
export const grammarRuns = (sentence: Sentence, notes: GrammarNote[]): TokenRun[] => {
  return runsOf(
    sentence,
    notes.filter((note) => note.sentence === sentence.index),
  ).map(({ items, tokens }) => ({ notes: items, tokens }));
};

/** The words of a short text, grouped by whether they are in the phrase. */
export const phraseRuns = (text: Text, phrase: string) => {
  return runsOf(text, [{ phrase }]).map(({ items, tokens }) => ({
    marked: items.length > 0,
    tokens,
  }));
};

/** Ends a clause. Not brackets: a quote belongs to the clause around it. */
const CLAUSE_END = /[、。！？]/;

/** The part of a sentence between commas that has the phrase. Null if the phrase is not in it. */
export const clauseOf = ({ ja, tokens }: Text, phrase: string): Text | null => {
  let start = ja.indexOf(phrase);
  if (start < 0 || phrase === '') return null;
  let end = start + phrase.length;
  while (start > 0 && !CLAUSE_END.test(ja.charAt(start - 1))) start -= 1;
  while (end < ja.length && !CLAUSE_END.test(ja.charAt(end))) end += 1;

  let position = 0;
  const inside = tokens.filter(({ surface }) => {
    const from = position;
    position += surface.length;
    return from < end && start < position;
  });
  return { ja: ja.slice(start, end), tokens: inside };
};
