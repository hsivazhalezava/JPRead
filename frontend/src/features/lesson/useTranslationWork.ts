import { useState } from 'react';
import type { SentenceFeedback } from '../../api/types';
import { isRecord } from '../../utils/guards';

/** What the learner typed and opened, by sentence index. */
export interface TranslationWork {
  answers: Record<number, string>;
  revealed: number[];
}

const isWork = (value: unknown): value is TranslationWork => {
  return isRecord(value) && isRecord(value.answers) && Array.isArray(value.revealed);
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

const translationsStorageKey = (lessonId: string) => `translations:${lessonId}`;

/** For a lesson that was deleted. */
export const forgetTranslations = (lessonId: string): void => {
  try {
    localStorage.removeItem(translationsStorageKey(lessonId));
  } catch {
    // Storage is blocked, so nothing was kept in it.
  }
};

/**
 * The learner's work on a lesson, kept in this browser. The server has only the translations that
 * were sent to the coach. They fill the sentences this browser knows nothing about.
 */
export const useTranslationWork = (
  lessonId: string,
  feedback: SentenceFeedback[],
): [TranslationWork, (work: TranslationWork) => void] => {
  const key = translationsStorageKey(lessonId);
  const [work, setWork] = useState(() => {
    const stored = read(key);
    const sent = Object.fromEntries(feedback.map((f) => [f.sentence, f.translation]));
    return { ...stored, answers: { ...sent, ...stored.answers } };
  });
  const save = (changed: TranslationWork) => {
    setWork(changed);
    try {
      localStorage.setItem(key, JSON.stringify(changed));
    } catch {
      // Storage is full or blocked: the work stays until the page is left.
    }
  };
  return [work, save];
};
