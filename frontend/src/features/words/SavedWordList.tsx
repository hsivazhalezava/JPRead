import { API_ROOT, apiPaths } from '../../api/paths';
import type { SavedWord } from '../../api/types';
import { ButtonLink } from '../../components/ButtonLink';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { count } from '../../utils/format';
import { DictionaryCredit } from './DictionaryCredit';
import { NoEntries } from './NoEntries';
import { useRemovable } from './useRemovable';
import { WordSearch } from './WordSearch';
import styles from './WordsPage.module.css';

export const SavedWordList = () => {
  const { items, left, error, reload, changeError, rows } = useRemovable<SavedWord>({
    path: apiPaths.words,
    itemPath: apiPaths.word,
  });
  if (!items) return <LoadState error={error} onRetry={reload} />;
  if (items.length === 0) {
    return (
      <NoEntries title="No saved words yet">
        While you read, press <strong>Save word</strong> on a word card or in the glossary. Saved
        words can be exported for Anki.
      </NoEntries>
    );
  }
  return (
    <>
      <div className={styles.top}>
        <span role="status">{count(left.length, 'saved word')}</span>
        {left.length > 0 && (
          <ButtonLink to={API_ROOT + apiPaths.wordsExport} reloadDocument download>
            Export CSV for Anki
          </ButtonLink>
        )}
      </div>
      <ErrorText error={changeError} />
      <WordSearch words={items} dateLabel="Saved" dateOf={(word) => word.saved_at} rows={rows} />
      <DictionaryCredit words={left} />
    </>
  );
};
