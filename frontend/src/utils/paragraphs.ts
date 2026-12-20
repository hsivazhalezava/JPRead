/**
 * Positions of the sentences that start a paragraph, the first one included. The API gives the
 * text and its sentences, but not which paragraph a sentence is in. Paragraphs have an empty line
 * between them; a single line break is only a new line, as in SCP stories.
 */
export const paragraphStarts = (
  text: string,
  sentences: readonly { ja: string }[],
): Set<number> => {
  const starts = new Set<number>();
  let end = 0;
  sentences.forEach(({ ja }, i) => {
    const start = text.indexOf(ja, end);
    if (start === -1) return; // not in the text as it is: no gap here
    if (i === 0 || /\n\s*\n/.test(text.slice(end, start))) starts.add(i);
    end = start + ja.length;
  });
  return starts;
};
