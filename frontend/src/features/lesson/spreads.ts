/** The pages that are shown together: the cover alone, then two at a time, as in a paper book. */
export const makeSpreads = (pageCount: number): number[][] => {
  const spreads = pageCount > 0 ? [[1]] : [];
  for (let page = 2; page <= pageCount; page += 2) {
    spreads.push(page < pageCount ? [page, page + 1] : [page]);
  }
  return spreads;
};

export const spreadLabel = (pages: number[], pageCount: number): string => {
  return `${pages.length > 1 ? 'Pages' : 'Page'} ${pages.join('-')} of ${pageCount}`;
};
