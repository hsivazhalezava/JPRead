/** Pass it as a `ref` to give an element the focus when it appears. Do not wrap it in an inline
 *  function: React calls a new ref function on every render, which would take the focus again. */
export const focusElement = (element: HTMLElement | null): void => element?.focus();
