import { useRef, useState, type ReactNode } from 'react';
import { Button } from '../../components/Button';
import { IconButton } from '../../components/IconButton';
import { CloseIcon } from '../../components/CloseIcon';
import type { WordFailure, WordLists } from './useWordLists';
import styles from './WordErrors.module.css';

interface WordErrorsProps {
  wordLists: WordLists;
}

export const WordErrors = ({ wordLists: { saved, known } }: WordErrorsProps) => {
  return (
    <div className={styles.corner}>
      <div className={styles.popups}>
        {saved.failure && (
          <WordError failure={saved.failure}>
            {saved.failure.adding ? (
              <>Couldn&apos;t save {japanese(saved.failure)}.</>
            ) : (
              <>Couldn&apos;t remove {japanese(saved.failure)} from the saved words.</>
            )}
          </WordError>
        )}
        {known.failure && (
          <WordError failure={known.failure}>
            {known.failure.adding ? (
              <>Couldn&apos;t mark {japanese(known.failure)} as known.</>
            ) : (
              <>Couldn&apos;t remove {japanese(known.failure)} from the known words.</>
            )}
          </WordError>
        )}
      </div>
    </div>
  );
};

const japanese = ({ word }: WordFailure) => <span lang="ja">{word}</span>;

interface WordErrorProps {
  failure: WordFailure;
  children: ReactNode;
}

const WordError = ({ failure, children }: WordErrorProps) => {
  const popup = useRef<HTMLDivElement>(null);
  const [focusedBefore] = useState(() => document.activeElement);
  // Both buttons unmount with the popup, so the focus goes back to where it was. If that element is
  // gone too, as in a closed card, it goes to the text.
  const giveFocusBack = () => {
    const target = focusedBefore?.isConnected
      ? focusedBefore
      : popup.current?.closest('[data-step-panel]');
    if (target instanceof HTMLElement) target.focus();
  };
  return (
    <div ref={popup} role="alert" className={styles.popup}>
      <span aria-hidden="true" className={styles.sign}>
        !
      </span>
      <div className={styles.message}>
        <strong>{children}</strong>
        <p>Nothing was changed. Try again, or wait a moment and try later.</p>
        <p className={styles.raw}>{failure.error}</p>
        <Button
          size="small"
          onClick={() => {
            giveFocusBack();
            failure.retry();
          }}
        >
          Try again
        </Button>
      </div>
      <IconButton
        variant="quiet"
        size="small"
        label="Close"
        onClick={() => {
          giveFocusBack();
          failure.dismiss();
        }}
      >
        <CloseIcon />
      </IconButton>
    </div>
  );
};
