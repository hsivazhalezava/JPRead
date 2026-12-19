import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { Source, type RunRequest, type RunStarted } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { Field } from '../../components/Field';
import { useAction } from '../../hooks/useAction';
import { classNames } from '../../utils/classNames';
import styles from './PasteForm.module.css';

// As in backend/digest/api/schemas.py and sources/paste.py.
const MAX_TITLE = 200;
const MAX_TEXT = 20_000;

interface PasteFormProps {
  /** Something a lesson needs is missing, or a run is being started. */
  disabled?: boolean;
  onStarted: (runId: string) => void | Promise<void>;
}

/** Makes a private lesson from the learner's own text. */
export const PasteForm = ({ disabled = false, onStarted }: PasteFormProps) => {
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [stored, setStored] = useState(false);
  const { busy, error, run } = useAction();

  const makeLesson = () =>
    void run(async () => {
      // If only the start fails, the text must not be stored a second time.
      if (!stored) await post(apiPaths.paste, { title, text });
      setStored(true);
      const request: RunRequest = { source: Source.PASTE, new_run: true };
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await onStarted(id);
    });

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        makeLesson();
      }}
    >
      <fieldset disabled={busy || stored}>
        <legend>Your text</legend>
        <Field label="Title">
          {(control) => (
            <input
              {...control}
              type="text"
              required
              maxLength={MAX_TITLE}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          )}
        </Field>
        <Field label="Japanese text">
          {(control) => (
            <textarea
              {...control}
              className={classNames(control.className, styles.text)}
              lang="ja"
              rows={8}
              required
              maxLength={MAX_TEXT}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          )}
        </Field>
      </fieldset>
      <p>
        For your own study only: the app never exports this text. To make the lesson, it is sent to
        Google Gemini&apos;s free tier, which may use it to improve its products, and to Langfuse if
        you use that. Do not paste anything confidential. A long text becomes several lessons.
      </p>
      <Button
        variant="primary"
        type="submit"
        busy={busy}
        disabled={disabled || !title.trim() || !text.trim()}
      >
        Make lesson from this text
      </Button>
      {busy && <p role="status">Starting...</p>}
      <ErrorText error={error} />
      {error && stored && (
        <p>
          The text is stored. Try again here, or later on the Today screen with the source Pasted
          text.
        </p>
      )}
    </form>
  );
};
