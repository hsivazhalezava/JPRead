import type { ReactNode } from 'react';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { count } from '../../utils/format';
import { CloseIcon } from '../../components/CloseIcon';
import styles from './TranslateActions.module.css';
import type { Coach } from './useCoach';

interface TranslateActionsProps {
  total: number;
  translated: number;
  /** Number of translations without feedback. */
  waiting: number;
  coach: Pick<Coach, 'busy' | 'error'>;
  onAsk: () => void;
  /** Number of reference translations that are shown. */
  revealed: number;
  onRevealAll: () => void;
  onHideAll: () => void;
  onClose: () => void;
  children: ReactNode;
}

/** Side column of the Translate step. */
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
      <section>
        <div className={styles.head}>
          <h2>Your translations</h2>
          <IconButton variant="quiet" size="small" label="Hide your translations" onClick={onClose}>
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
            {translated > 0 && waiting === 0 ? 'All translations have feedback' : 'Get feedback'}
          </Button>
          <Button disabled={revealed === total} onClick={onRevealAll}>
            Reveal all references
          </Button>
          <Button disabled={revealed === 0} onClick={onHideAll}>
            Hide all references
          </Button>
        </div>
        <p className={styles.small}>
          The coach comments on meaning, not wording. Feedback does not reveal the references.
        </p>
        {coach.busy && <p role="status">Getting feedback...</p>}
        {coach.error && (
          <div role="alert" className={styles.failed}>
            <p>
              <strong>The coach could not give feedback.</strong> Your translations are kept.
            </p>
            <p className={styles.raw}>{coach.error}</p>
            <Button disabled={waiting === 0} onClick={onAsk}>
              Try again
            </Button>
          </div>
        )}
      </section>
      <p className={styles.privacy}>
        When you ask for feedback, your translations are sent to the AI provider in your
        configuration, by default Google Gemini. On its free tier Google may use them to improve its
        products.
      </p>
      <div className={styles.end}>{children}</div>
    </div>
  );
};
