import { API_ROOT, apiPaths } from '../../api/paths';
import type { SavedWord } from '../../api/types';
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

export const SavedWordList = () => {
  const { data, error, reload, busy, changeError, removed, onRemove, onUndo } =
    useRemovable<SavedWord>({
      path: apiPaths.words,
      itemPath: apiPaths.word,
    });
  if (!data) return <LoadState error={error} onRetry={reload} />;
  return (
    <>
      {data.length > 0 && (
        <div className={styles.top}>
          <span>{count(data.length, 'saved word')}</span>
          <ButtonLink to={API_ROOT + apiPaths.wordsExport} reloadDocument download>
            Export CSV for Anki
          </ButtonLink>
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
            dateLabel="Saved"
            dateOf={(word) => word.saved_at}
            disabled={busy}
            onRemove={onRemove}
          />
          <ExportNote words={data} />
        </>
      ) : (
        <NoWords />
      )}
    </>
  );
};

const ExportNote = ({ words }: { words: SavedWord[] }) => {
  return (
    <section className={styles.note}>
      <p>
        The CSV has three columns: word, reading and meaning. When you import it, pick a note type
        with three fields and match them to the columns. There are no flashcards in this app.
      </p>
      <DictionaryCredit words={words} />
    </section>
  );
};

const NoWords = () => {
  const preview = (
    <>
      <div className={styles.card}>
        <strong lang="ja">発表</strong> <small lang="ja">はっぴょう</small>
        <div>announcement</div>
        <span className={styles.save}>Save word</span>
      </div>
      <p lang="ja" className={styles.sentence}>
        新しいルールを<span className={styles.marked}>発表</span>しました。
      </p>
    </>
  );
  return (
    <EmptyState title="No saved words yet" preview={preview}>
      <p>
        While you read a lesson, click a word you want to keep and choose <strong>Save word</strong>
        . Glossary rows have Save word too.
      </p>
      <p>Saved words collect here, ready to export to Anki.</p>
      <ButtonLink variant="primary" to={AppRoute.TODAY}>
        Go to Today
      </ButtonLink>
    </EmptyState>
  );
};
