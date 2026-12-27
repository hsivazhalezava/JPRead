import type { ReactNode } from 'react';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { Notice } from '../../components/Notice';
import { count } from '../../utils/format';
import { CloseIcon } from '../../components/CloseIcon';
import styles from './TranslateActions.module.css';
import type { Coach } from './useCoach';

interface TranslateActionsProps {
  total: number;
  translated: number;
  /** Translations without feedback. */
  waiting: number;
  coach: Pick<Coach, 'busy' | 'error'>;
  onAsk: () => void;
  /** References that are shown. */
  revealed: number;
  onRevealAll: () => void;
  onHideAll: () => void;
  onClose: () => void;
  /** The end of the lesson. */
  children: ReactNode;
}

const askLabel = (translated: number, waiting: number): string => {
  if (waiting > 0) return `Get feedback on ${count(waiting, 'translation')}`;
  return translated > 0 ? 'All translations have feedback' : 'Get feedback';
};

/** The side column of Translate. */
export const TranslateActions = ({
  total,
  translated,
  waiting,
  coach,
  onAsk,
  revealed,
  onRevealAll,
  onHideAll,
  onClose,
  children,
}: TranslateActionsProps) => {
  return (
    <div className={styles.actions}>
      <section aria-label="Your translations">
        <div className={styles.head}>
          <h2>Your translations</h2>
          <IconButton quiet label="Hide your translations" onClick={onClose}>
            <CloseIcon />
          </IconButton>
        </div>
        <p>
          {translated} of {count(total, 'sentence')} translated
        </p>
        <div className={styles.buttons}>
          <Button
            variant="primary"
            className={styles.ask}
            busy={coach.busy}
            disabled={waiting === 0}
            onClick={onAsk}
          >
            {askLabel(translated, waiting)}
          </Button>
          <Button disabled={revealed === total} onClick={onRevealAll}>
            Reveal all references
          </Button>
          <Button disabled={revealed === 0} onClick={onHideAll}>
            Hide all references
          </Button>
        </div>
        {coach.busy && <p role="status">Getting feedback...</p>}
        {coach.error && (
          <Notice tone="bad" role="alert">
            <p>
              <strong>Could not get feedback.</strong> Your translations are kept.
            </p>
            <p>{coach.error}</p>
            <Button disabled={waiting === 0} onClick={onAsk}>
              Try again
            </Button>
          </Notice>
        )}
        <p className={styles.small}>
          The coach comments on meaning, not wording. Feedback does not reveal the references.
        </p>
      </section>
      <p className={styles.privacy}>
        What you type stays in this browser until you ask for feedback. Then it is stored with the
        lesson and sent to the AI provider in your configuration, by default Google Gemini. On its
        free tier Google may use it to improve its products.
      </p>
      <div className={styles.end}>{children}</div>
    </div>
  );
};
