// An empty line separates paragraphs. A single line break, as in SCP stories, does not start a new
// one.
const PARAGRAPH_BREAK = /\n\s*\n/;

interface WithText {
  ja: string;
}

/**
 * The characters between each sentence and the one before it. The API does not say which paragraph
 * a sentence is in, but the line breaks in this gap do. Empty if the sentence is not in the text.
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
  /** Index in the whole text, not in the paragraph. */
  position: number;
  startsNewLine: boolean;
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
    paragraphs.at(-1)?.push({ sentence, position, startsNewLine: !starts && gap.includes('\n') });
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
 * Puts the paragraphs of two versions of a text side by side, one pair per row. If their numbers
 * differ, simplifying has joined or split some, and it is not known which belong together. All of
 * them then go into a single row.
 */
export const paragraphRows = <L, R>(left: L[], right: R[]): ParagraphRow<L, R>[] => {
  if (left.length !== right.length) return [{ left, right }];
  return left.map((paragraph, i) => ({ left: [paragraph], right: right.slice(i, i + 1) }));
};
