import { post, remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { SavedWord } from '../../api/types';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { sameReading } from '../../utils/kana';

export interface SavedWords {
  isSaved: (word: string, reading: string) => boolean;
  /** Save the word, or remove it if it is saved. */
  toggle: (word: string, reading: string) => void;
  /** False until the list is loaded, and while a change is being saved. */
  ready: boolean;
  error: string | null;
}

/** The learner's word list, as the words of a lesson need it. */
export const useSavedWords = (lessonId: string): SavedWords => {
  const { data, error, setData } = useGet<SavedWord[]>(apiPaths.words);
  const { busy, error: saveError, run } = useAction();
  const words = data ?? [];
  const find = (word: string, reading: string) =>
    words.find((w) => w.word === word && sameReading(w.reading, reading));

  return {
    isSaved: (word, reading) => find(word, reading) !== undefined,
    toggle: (word, reading) =>
      void run(async () => {
        const saved = find(word, reading);
        if (saved) {
          await remove(apiPaths.word(saved.id));
          setData(words.filter((w) => w !== saved));
        } else {
          const body = { lesson_id: lessonId, word, reading };
          setData([await post<SavedWord>(apiPaths.words, body), ...words]);
        }
      }),
    ready: data !== null && !busy,
    error: saveError ?? error,
  };
};
