import { apiPaths } from '../../api/paths';
import type { KnownGrammar } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { EmptyState } from '../../components/EmptyState';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { count } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { KnownGrammarTable } from './KnownGrammarTable';
import { RemovedNotice } from './RemovedNotice';
import { useRemovable } from './useRemovable';
import styles from './WordsPage.module.css';

export const KnownGrammarList = () => {
  const { data, error, reload, busy, changeError, removed, onRemove, onUndo } =
    useRemovable<KnownGrammar>({
      path: apiPaths.knownGrammar,
      itemPath: apiPaths.knownPattern,
      addAgain: ({ lesson_id, pattern }) => ({ lesson_id, pattern }),
    });
  if (!data) return <LoadState error={error} onRetry={reload} />;
  return (
    <>
      {data.length > 0 && (
        <div className={styles.top}>
          <span>{count(data.length, 'known pattern')}. New lessons do not explain them.</span>
        </div>
      )}
      <ErrorText error={changeError} />
      <RemovedNotice
        name={removed?.pattern ?? null}
        busy={busy}
        onUndo={() => removed && onUndo(removed)}
      />
      {data.length > 0 ? (
        <KnownGrammarTable patterns={data} disabled={busy} onRemove={onRemove} />
      ) : (
        <NoGrammar />
      )}
    </>
  );
};

const NoGrammar = () => {
  const preview = (
    <div className={styles.card}>
      <strong lang="ja">〜によると</strong>
      <div>according to</div>
      <span className={styles.save}>I know this</span>
    </div>
  );
  return (
    <EmptyState title="No known grammar yet" preview={preview}>
      <p>
        In the Read step, open a grammar note you do not need and choose{' '}
        <strong>I know this</strong>.
      </p>
      <p>New lessons do not explain the patterns in this list.</p>
      <ButtonLink variant="primary" to={AppRoute.TODAY}>
        Go to Today
      </ButtonLink>
    </EmptyState>
  );
};
