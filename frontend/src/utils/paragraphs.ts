// Paragraphs have an empty line between them. A single line break is only a new line, as in SCP
// stories.
const PARAGRAPH_BREAK = /\n\s*\n/;

interface WithText {
  ja: string;
}

/**
 * What is in the text right before each sentence. The API gives the text and its sentences, but
 * not which paragraph a sentence is in. Empty for a sentence that is not in the text as it is.
 */
const gapsBefore = (text: string, sentences: readonly WithText[]): string[] => {
  let end = 0;
  return sentences.map(({ ja }) => {
    const start = text.indexOf(ja, end);
    if (start === -1) return '';
    const gap = text.slice(end, start);
    end = start + ja.length;
    return gap;
  });
};

const startsParagraph = (gap: string, position: number): boolean => {
  return position === 0 || PARAGRAPH_BREAK.test(gap);
};

/** Positions of the sentences that start a paragraph, the first one included. */
export const paragraphStarts = (text: string, sentences: readonly WithText[]): Set<number> => {
  const gaps = gapsBefore(text, sentences);
  return new Set(gaps.flatMap((gap, i) => (startsParagraph(gap, i) ? [i] : [])));
};

export interface PlacedSentence<T> {
  sentence: T;
  /** In the whole text, from 0. */
  position: number;
  /** On a new line of the same paragraph. */
  newLine: boolean;
}

export const sentenceParagraphs = <T extends WithText>(
  text: string,
  sentences: readonly T[],
): PlacedSentence<T>[][] => {
  const gaps = gapsBefore(text, sentences);
  const paragraphs: PlacedSentence<T>[][] = [];
  sentences.forEach((sentence, position) => {
    const gap = gaps[position] ?? '';
    const starts = startsParagraph(gap, position);
    if (starts) paragraphs.push([]);
    paragraphs.at(-1)?.push({ sentence, position, newLine: !starts && gap.includes('\n') });
  });
  return paragraphs;
};

export const textParagraphs = (text: string): string[] => {
  return text.trim().split(PARAGRAPH_BREAK);
};

interface ParagraphRow<L, R> {
  left: L[];
  right: R[];
}

/**
 * The paragraphs of two versions of a text, in rows. Simplifying can join or split paragraphs.
 * Then it is not known which belong together, and each text runs on in its own column, in one row.
 */
export const paragraphRows = <L, R>(left: L[], right: R[]): ParagraphRow<L, R>[] => {
  if (left.length !== right.length) return [{ left, right }];
  return left.map((paragraph, i) => ({ left: [paragraph], right: right.slice(i, i + 1) }));
};
