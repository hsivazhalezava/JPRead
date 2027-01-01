import type { GrammarNote, Sentence, Token } from '../../api/types';

/** A word as the text shows it: a token with the endings that belong to it. */
export interface TextWord {
  surface: string;
  /** The first token, which has the dictionary form, the level and the forms of the word. */
  token: Token;
  parts: Token[];
  /** Of the first token in the sentence, from 0. */
  position: number;
}

/** Words side by side that belong to the same grammar notes, or to none. */
export interface WordRun {
  notes: GrammarNote[];
  words: TextWord[];
}

type Text = Pick<Sentence, 'ja' | 'tokens'>;

const wordsOf = (tokens: Token[]): TextWord[] => {
  const words: TextWord[] = [];
  let end = 0;
  tokens.forEach((token, position) => {
    if (position < end) return; // an ending of the word before
    const parts = tokens.slice(position, position + 1 + token.endings);
    end = position + parts.length;
    words.push({ surface: parts.map((part) => part.surface).join(''), token, parts, position });
  });
  return words;
};

const same = <T>(a: T[], b: T[]): boolean => {
  return a.length === b.length && a.every((item, i) => item === b[i]);
};

const runsOf = <T extends { phrase: string }, W extends { surface: string }>(
  ja: string,
  words: W[],
  items: T[],
) => {
  const places = items
    .filter(({ phrase }) => phrase !== '')
    .map((item) => ({ item, start: ja.indexOf(item.phrase) }))
    .filter(({ start }) => start >= 0);

  const runs: { items: T[]; words: W[] }[] = [];
  let start = 0;
  for (const word of words) {
    const end = start + word.surface.length;
    const here = places
      .filter((place) => place.start < end && start < place.start + place.item.phrase.length)
      .map((place) => place.item);
    const last = runs.at(-1);
    if (last && same(last.items, here)) last.words.push(word);
    else runs.push({ items: here, words: [word] });
    start = end;
  }
  return runs;
};

/**
 * The words of a sentence, grouped by the notes whose phrase they are in. A phrase that is there
 * twice counts once, at its first place. A word that is only partly in a phrase is in it.
 */
export const grammarRuns = (sentence: Sentence, notes: GrammarNote[]): WordRun[] => {
  return runsOf(
    sentence.ja,
    wordsOf(sentence.tokens),
    notes.filter((note) => note.sentence === sentence.index),
  ).map(({ items, words }) => ({ notes: items, words }));
};

/**
 * The tokens of a short text, grouped by whether they are in the phrase. Not whole words, so that
 * the mark fits the phrase more closely than in Read, where a word is one button.
 */
export const phraseRuns = ({ ja, tokens }: Text, phrase: string) => {
  const parts = tokens.map((token, position) => ({ surface: token.surface, token, position }));
  return runsOf(ja, parts, [{ phrase }]).map(({ items, words }) => ({
    marked: items.length > 0,
    tokens: words,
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
