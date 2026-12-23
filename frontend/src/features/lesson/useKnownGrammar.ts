import { get, post, remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type { KnownGrammar, KnownNote } from '../../api/types';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';

export interface KnownNotes {
  isKnown: (pattern: string) => boolean;
  /** Mark the pattern of a note as known, or undo it. */
  toggle: (pattern: string) => void;
  /** False until the list is loaded. */
  ready: boolean;
  error: string | null;
}

/** Which grammar notes of a lesson the learner knows. The server compares the spellings. */
export const useKnownGrammar = (lessonId: string): KnownNotes => {
  const path = apiPaths.lessonKnownGrammar(lessonId);
  const { data, error, setData } = useGet<KnownNote[]>(path);
  const { busy, error: changeError, run } = useAction();
  const find = (pattern: string) => data?.find((note) => note.pattern === pattern);

  const change = async (pattern: string) => {
    const known = find(pattern);
    if (known) {
      for (const id of known.known_ids) await remove(apiPaths.knownPattern(id));
    } else {
      await post<KnownGrammar>(apiPaths.knownGrammar, { lesson_id: lessonId, pattern });
    }
    setData(await get<KnownNote[]>(path)); // other notes can match the pattern too
  };

  return {
    isKnown: (pattern) => find(pattern) !== undefined,
    // The button is not disabled while busy: it would lose the keyboard focus.
    toggle: (pattern) => {
      if (!busy) void run(() => change(pattern));
    },
    ready: data !== null,
    error: changeError ?? error,
  };
};
