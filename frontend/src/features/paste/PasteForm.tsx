import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { Source, type RunRequest, type RunStarted } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { Field } from '../../components/Field';
import { useAction } from '../../hooks/useAction';
import { classNames } from '../../utils/classNames';
import { count } from '../../utils/format';
import styles from './PasteForm.module.css';

// As in backend/digest/api/schemas.py and sources/paste.py.
const MAX_TITLE = 200;
const MAX_TEXT = 20_000;
const UNTITLED = '無題';

/** The sentences are a guess: the app splits the text itself. */
const describeText = (text: string): string => {
  const characters = text.replace(/\s/g, '').length;
  if (characters === 0) return 'Nothing pasted yet';
  const sentences = Math.max(1, text.match(/[。！？!?]+/g)?.length ?? 0);
  return `${count(characters, 'character')}, about ${count(sentences, 'sentence')}`;
};

interface PasteFormProps {
  /** Something a lesson needs is missing, or a run is being started. */
  disabled?: boolean;
  onStarted: (runId: string) => void | Promise<void>;
  onCancel?: () => void;
}

/** Makes a private lesson from the learner's own text. */
export const PasteForm = ({ disabled = false, onStarted, onCancel }: PasteFormProps) => {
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

  return (
    <form
      className={styles.form}
      onSubmit={(event) => {
        event.preventDefault();
        makeLesson();
      }}
    >
      <fieldset disabled={busy || stored}>
        <Field label="Title">
          {(control) => (
            <input
              {...control}
              className={classNames(control.className, styles.title)}
              type="text"
              lang="ja"
              placeholder={UNTITLED}
              maxLength={MAX_TITLE}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          )}
        </Field>
        <Field label="Japanese text" fill>
          {(control) => (
            <textarea
              {...control}
              className={classNames(control.className, styles.text)}
              lang="ja"
              rows={8}
              placeholder="ここに日本語の文章を貼り付けてください。"
              required
              maxLength={MAX_TEXT}
              value={text}
              onChange={(event) => setText(event.target.value)}
            />
          )}
        </Field>
      </fieldset>
      <div className={styles.footer}>
        <div className={styles.note}>
          <strong role="status">{describeText(text)}</strong>
          <br />
          For your own study only: the app never exports this text. To make the lesson, it is sent
          to the AI provider in your configuration, by default Google Gemini, and to Langfuse if you
          use that. On Gemini&apos;s free tier Google may use it to improve its products. Do not
          paste anything confidential. A long text becomes several lessons.
        </div>
        {onCancel && (
          <Button variant="link" onClick={onCancel}>
            Cancel
          </Button>
        )}
        <Button variant="primary" type="submit" busy={busy} disabled={disabled || !text.trim()}>
          Make lesson
        </Button>
      </div>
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
