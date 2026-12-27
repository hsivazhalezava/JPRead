import { apiPaths } from '../../api/paths';
import type { KnownWord } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { EmptyState } from '../../components/EmptyState';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { count } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { DictionaryCredit } from './DictionaryCredit';
import { RemovedNotice } from './RemovedNotice';
import { useRemovable } from './useRemovable';
import { WordSearch } from './WordSearch';
import styles from './WordsPage.module.css';

export const KnownWordList = () => {
  const { data, error, reload, busy, changeError, removed, onRemove, onUndo } =
    useRemovable<KnownWord>({
      path: apiPaths.knownWords,
      itemPath: apiPaths.knownWord,
    });
  if (!data) return <LoadState error={error} onRetry={reload} />;
  return (
    <>
      {data.length > 0 && (
        <div className={styles.top}>
          <span>{count(data.length, 'known word')}. Later lessons do not count them as hard.</span>
        </div>
      )}
      <ErrorText error={changeError} />
      <RemovedNotice
        name={removed?.word ?? null}
        busy={busy}
        onUndo={() => removed && onUndo(removed)}
      />
      {data.length > 0 ? (
        <>
          <WordSearch
            words={data}
            dateLabel="Marked"
            dateOf={(word) => word.known_at}
            disabled={busy}
            onRemove={onRemove}
          />
          <section className={styles.note}>
            <DictionaryCredit words={data} />
          </section>
        </>
      ) : (
        <NoWords />
      )}
    </>
  );
};

const NoWords = () => {
  const preview = (
    <div className={styles.card}>
      <strong lang="ja">逆転</strong> <small lang="ja">ぎゃくてん</small>
      <div>comeback, reversal</div>
      <span className={styles.save}>I know this</span>
    </div>
  );
  return (
    <EmptyState title="No known words yet" preview={preview}>
      <p>
        While you read, press <strong>I know this</strong> on a word above your level.
      </p>
      <p>Later lessons do not count the words in this list as hard.</p>
      <ButtonLink variant="primary" to={AppRoute.TODAY}>
        Go to Today
      </ButtonLink>
    </EmptyState>
  );
};
