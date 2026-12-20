export const pageCount = (total: number, size: number): number => {
  return Math.max(1, Math.ceil(total / size));
};

/** The items of a page, or of the last one if there are fewer pages now. */
export const pageOf = <T>(items: T[], page: number, size: number): { rows: T[]; page: number } => {
  const shown = Math.min(page, pageCount(items.length, size) - 1);
  return { rows: items.slice(shown * size, (shown + 1) * size), page: shown };
};

const ALL_SHOWN = 7;

/** The first, the last and those around the open page. Null stands for the ones left out. */
export const pageNumbers = (page: number, pages: number): (number | null)[] => {
  const all = Array.from({ length: pages }, (_, i) => i);
  if (pages <= ALL_SHOWN) return all;
  const shown = all.filter((n) => n === 0 || n === pages - 1 || Math.abs(n - page) <= 1);
  return shown.flatMap((n, i) => (i > 0 && n - (shown[i - 1] ?? n) > 1 ? [null, n] : [n]));
};
