import { apiPaths } from '../../api/paths';
import type { KnownWord } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { count } from '../../utils/format';
import { DictionaryCredit } from './DictionaryCredit';
import { NoEntries } from './NoEntries';
import { useRemovable } from './useRemovable';
import { WordSearch } from './WordSearch';
import styles from './WordsPage.module.css';

export const KnownWordList = () => {
  const { items, left, error, reload, changeError, rows } = useRemovable<KnownWord>({
    path: apiPaths.knownWords,
    itemPath: apiPaths.knownWord,
  });
  if (!items) return <LoadState error={error} onRetry={reload} />;
  if (items.length === 0) {
    return (
      <NoEntries title="No known words yet">
        While you read, press <strong>I know this</strong> on a word above your level. Later lessons
        then don&apos;t count it as hard.
      </NoEntries>
    );
  }
  return (
    <>
      <div className={styles.top}>
        <span role="status">
          {count(left.length, 'known word')}. Later lessons don&apos;t count them as hard.
        </span>
      </div>
      <ErrorText error={changeError} />
      <WordSearch words={items} dateLabel="Marked" dateOf={(word) => word.known_at} rows={rows} />
      <DictionaryCredit words={left} />
    </>
  );
};
