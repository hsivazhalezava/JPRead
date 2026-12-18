import { useCallback, useState } from 'react';

/** What the learner typed and opened, by sentence index. */
export interface TranslationWork {
  answers: Record<number, string>;
  revealed: number[];
}

const isWork = (value: unknown): value is TranslationWork => {
  return (
    typeof value === 'object' &&
    value !== null &&
    'answers' in value &&
    typeof value.answers === 'object' &&
    value.answers !== null &&
    'revealed' in value &&
    Array.isArray(value.revealed)
  );
};

const read = (key: string): TranslationWork => {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(key) ?? 'null');
    if (isWork(stored)) return stored;
  } catch {
    // Not readable: start empty.
  }
  return { answers: {}, revealed: [] };
};

/** The learner's work on a lesson, kept in this browser until M5 stores it on the server. */
export const useTranslationWork = (
  lessonId: string,
): [TranslationWork, (work: TranslationWork) => void] => {
  const key = `translations:${lessonId}`;
  const [work, setWork] = useState(() => read(key));
  const save = useCallback(
    (changed: TranslationWork) => {
      setWork(changed);
      try {
        localStorage.setItem(key, JSON.stringify(changed));
      } catch {
        // Storage is full or blocked: the work stays until the page is left.
      }
    },
    [key],
  );
  return [work, save];
};
