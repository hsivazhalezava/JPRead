/** Joins the class names that apply. */
export const classNames = (...names: (string | false | undefined)[]): string => {
  return names.filter(Boolean).join(' ');
};
