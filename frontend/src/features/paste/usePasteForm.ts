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
  /** The text is saved on the server, so trying again only starts the lesson. */
  isTextStored: boolean;
  canSubmit: boolean;
  busy: boolean;
  error: string | null;
  makeLesson: () => void;
}

/** State of the paste form. It is not in PasteForm, because the submit button can be outside it. */
export const usePasteForm = (
  onStarted: (runId: string) => void | Promise<void>,
): PasteFormState => {
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [isTextStored, setIsTextStored] = useState(false);
  const { busy, error, run } = useAction();

  const makeLesson = () =>
    void run(async () => {
      // If only the start fails, the text must not be stored a second time.
      if (!isTextStored) await post(apiPaths.paste, { title: title.trim() || UNTITLED, text });
      setIsTextStored(true);
      const request: RunRequest = { source: Source.PASTE, new_run: true };
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await onStarted(id);
    });

  const canSubmit = text.trim() !== '' && !busy;
  return { title, setTitle, text, setText, isTextStored, canSubmit, busy, error, makeLesson };
};
