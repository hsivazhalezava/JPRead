const fold = (text: string): string => text.normalize('NFKC').trim().toLowerCase();

/** Whether one of the texts has the query in it. Full-width and half-width letters are the same. */
export const matches = (query: string, ...texts: (string | null)[]): boolean => {
  const wanted = fold(query);
  return texts.some((text) => text !== null && fold(text).includes(wanted));
};
