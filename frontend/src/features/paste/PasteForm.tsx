import type { ReactNode } from 'react';
import { ErrorText } from '../../components/ErrorText';
import { Field } from '../../components/Field';
import { classNames } from '../../utils/classNames';
import { count } from '../../utils/format';
import styles from './PasteForm.module.css';
import { UNTITLED, type PasteFormState } from './usePasteForm';

// As in backend/digest/api/schemas.py and sources/paste.py.
const MAX_TITLE = 200;
const MAX_TEXT = 20_000;

/** The sentences are a guess: the app splits the text itself. */
const describeText = (text: string): string => {
  const characters = text.replace(/\s/g, '').length;
  if (characters === 0) return 'Nothing pasted yet';
  const sentences = Math.max(1, text.match(/[。！？!?]+/g)?.length ?? 0);
  return `${count(characters, 'character')}, about ${count(sentences, 'sentence')}`;
};

interface PasteFormProps {
  form: PasteFormState;
  /** Something a lesson needs is missing, or a run is being started. */
  disabled?: boolean;
  /** Buttons, if they are not elsewhere on the screen. */
  children?: ReactNode;
}

export const PasteForm = ({ form, disabled = false, children }: PasteFormProps) => {
  const { title, setTitle, text, setText, stored, ready, busy, error, makeLesson } = form;
  return (
    <form
      className={styles.form}
      onSubmit={(event) => {
        event.preventDefault();
        if (ready && !disabled) makeLesson();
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
        {children}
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
