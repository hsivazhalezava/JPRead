import { apiPaths } from '../../api/paths';
import type { KnownGrammar } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { count } from '../../utils/format';
import { KnownGrammarTable } from './KnownGrammarTable';
import { NoEntries } from './NoEntries';
import { useRemovable } from './useRemovable';
import styles from './WordsPage.module.css';

export const KnownGrammarList = () => {
  const { items, left, error, reload, changeError, rows } = useRemovable<KnownGrammar>({
    path: apiPaths.knownGrammar,
    itemPath: apiPaths.knownPattern,
  });
  if (!items) return <LoadState error={error} onRetry={reload} />;
  if (items.length === 0) {
    return (
      <NoEntries title="No known grammar yet">
        While you read, press <strong>I know this</strong> in a grammar note. New lessons then
        don&apos;t explain it.
      </NoEntries>
    );
  }
  return (
    <>
      <div className={styles.top}>
        <span role="status">
          {count(left.length, 'known pattern')}. New lessons do not explain them.
        </span>
      </div>
      <ErrorText error={changeError} />
      <KnownGrammarTable patterns={items} rows={rows} />
    </>
  );
};
