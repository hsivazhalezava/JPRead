import { useState } from 'react';
import { post, remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { WordEntry } from '../../api/types';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { sameReading } from '../../utils/kana';

/** A word that could not be added to a list, or removed from it. */
export interface WordFailure {
  word: string;
  adding: boolean;
  error: string;
  retry: () => void;
  dismiss: () => void;
}

export interface WordList {
  has: (word: string, reading: string) => boolean;
  /** Add the word, or remove it if the list has it. */
  toggle: (word: string, reading: string) => void;
  /** False until the list is loaded. */
  ready: boolean;
  /** A change is being saved. Until then, toggle does nothing. */
  busy: boolean;
  /** Why the list could not be loaded. */
  error: string | null;
  failure: WordFailure | null;
}

/** The learner's words, as the words of a lesson need them. A word can be in both lists. */
export interface WordLists {
  saved: WordList;
  known: WordList;
}

interface WordKey {
  word: string;
  reading: string;
}

const useWordList = (
  lessonId: string,
  path: string,
  itemPath: (id: number) => string,
): WordList => {
  const { data, error, setData } = useGet<WordEntry[]>(path);
  const { busy, error: changeError, run } = useAction();
  const [asked, setAsked] = useState<WordKey | null>(null);
  const words = data ?? [];
  const find = ({ word, reading }: WordKey) =>
    words.find((w) => w.word === word && sameReading(w.reading, reading));

  const change = async (key: WordKey) => {
    const entry = find(key);
    if (entry) {
      await remove(itemPath(entry.id));
      setData(words.filter((w) => w !== entry));
    } else {
      setData([await post<WordEntry>(path, { lesson_id: lessonId, ...key }), ...words]);
    }
  };
  const toggle = (word: string, reading: string) => {
    if (busy) return;
    setAsked({ word, reading });
    void run(() => change({ word, reading }));
  };

  return {
    has: (word, reading) => find({ word, reading }) !== undefined,
    toggle,
    ready: data !== null,
    busy,
    error,
    failure:
      changeError && asked
        ? {
            word: asked.word,
            adding: find(asked) === undefined,
            error: changeError,
            retry: () => toggle(asked.word, asked.reading),
            dismiss: () => setAsked(null),
          }
        : null,
  };
};

export const useWordLists = (lessonId: string): WordLists => {
  return {
    saved: useWordList(lessonId, apiPaths.words, apiPaths.word),
    known: useWordList(lessonId, apiPaths.knownWords, apiPaths.knownWord),
  };
};
