import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { Source, type RunRequest, type RunStarted } from '../../api/types';
import { useAction } from '../../hooks/useAction';

export const UNTITLED = '無題';

export interface PasteFormState {
  title: string;
  setTitle: (title: string) => void;
  text: string;
  setText: (text: string) => void;
  /** The text is on the server, so only the start of its lesson can be tried again. */
  stored: boolean;
  /** There is a text to make a lesson from. */
  ready: boolean;
  busy: boolean;
  error: string | null;
  makeLesson: () => void;
}

/** The learner's own text and how to make a private lesson of it. The button can be elsewhere. */
export const usePasteForm = (
  onStarted: (runId: string) => void | Promise<void>,
): PasteFormState => {
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [stored, setStored] = useState(false);
  const { busy, error, run } = useAction();

  const makeLesson = () =>
    void run(async () => {
      // If only the start fails, the text must not be stored a second time.
      if (!stored) await post(apiPaths.paste, { title: title.trim() || UNTITLED, text });
      setStored(true);
      const request: RunRequest = { source: Source.PASTE, new_run: true };
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await onStarted(id);
    });

  const ready = text.trim() !== '' && !busy;
  return { title, setTitle, text, setText, stored, ready, busy, error, makeLesson };
};
