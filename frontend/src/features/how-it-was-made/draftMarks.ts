import type { Draft } from '../../api/types';

export interface TextPart {
  text: string;
  marked: boolean;
}

interface MarkedText {
  parts: TextPart[];
  /** What the checks named but the text does not have like that. */
  missing: string[];
}

const DIGIT = /[\d〇一二三四五六七八九十百千万億兆]/;

/** The checks read the text with full-width digits and letters made normal. */
const normalised = (text: string): string => {
  const normal = text.normalize('NFKC');
  return normal.length === text.length ? normal : text; // else the positions would be off
};

const positionsOf = (phrase: string, text: string): number[] => {
  const found: number[] = [];
  for (let at = text.indexOf(phrase); at !== -1; at = text.indexOf(phrase, at + phrase.length)) {
    found.push(at);
  }
  return found;
};

/** Without those inside a longer number: 3 is not in 13. */
const numberPositions = (number: string, text: string): number[] => {
  const isDigit = (at: number) => DIGIT.test(text.charAt(at));
  return positionsOf(number, text).filter((at) => {
    const last = at + number.length - 1;
    return !(isDigit(at) && isDigit(at - 1)) && !(isDigit(last) && isDigit(last + 1));
  });
};

const LONG_SENTENCE = /^(Long sentence \([^)]*\)): (.*)$/s; // from grading/rules.py

interface LongSentence {
  label: string;
  sentence: string;
}

/** A warning about a long sentence, apart from the sentence. Null for any other warning, and if
 *  the text does not have the sentence like that. */
export const longSentence = (warning: string, text: string): LongSentence | null => {
  const [, label, sentence] = LONG_SENTENCE.exec(warning) ?? [];
  return label && sentence && text.includes(sentence) ? { label, sentence } : null;
};

const phrasesOf = ({ text, grade, facts, fidelity }: Draft): string[] => {
  return [
    ...(grade?.offending_words.map((word) => word.surface) ?? []),
    ...(grade?.offending_grammar.map((issue) => issue.phrase) ?? []),
    ...(facts?.names ?? []),
    ...(fidelity?.issues.map((issue) => issue.draft_quote) ?? []),
    ...(grade?.warnings.map((warning) => longSentence(warning, text)?.sentence ?? '') ?? []),
  ].filter(Boolean); // an omission has no quote, and most warnings no sentence
};

const toParts = (text: string, marked: boolean[]): TextPart[] => {
  const parts: TextPart[] = [];
  for (let i = 0; i < text.length; i += 1) {
    const isMarked = marked[i] ?? false;
    const last = parts.at(-1);
    if (last?.marked === isMarked) last.text += text.charAt(i);
    else parts.push({ text: text.charAt(i), marked: isMarked });
  }
  return parts;
};

/** The text of a draft, with what its checks found. */
export const markProblems = (draft: Draft): MarkedText => {
  const text = normalised(draft.text);
  const marked: boolean[] = [];
  const missing = new Set<string>();
  const mark = (phrase: string, find: typeof positionsOf) => {
    const positions = find(normalised(phrase), text);
    if (positions.length === 0) missing.add(phrase);
    for (const at of positions) marked.fill(true, at, at + phrase.length);
  };
  marked.length = text.length;
  phrasesOf(draft).forEach((phrase) => mark(phrase, positionsOf));
  draft.facts?.numbers.forEach((number) => mark(number, numberPositions));
  return { parts: toParts(draft.text, marked), missing: [...missing] };
};
