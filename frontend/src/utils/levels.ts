/** Whether a JLPT level is harder than the target: N2 is above N3. */
export const isAbove = (level: string, target: string): boolean => level < target;
