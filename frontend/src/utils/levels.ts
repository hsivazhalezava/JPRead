/** Whether a JLPT level is harder than the target: N2 is above N3. */
export const isAbove = (level: string, target: string): boolean => level < target;

interface LeveledWord {
  surface: string;
  level: string | null;
}

/** A word with its JLPT level, if it has one: 握手 (N2). */
export const withLevel = ({ surface, level }: LeveledWord): string =>
  level === null ? surface : `${surface} (${level})`;
