import { useEffect, useRef, useState } from 'react';
import { post, remove } from '../../api/client';
import { API_ROOT, apiPaths } from '../../api/paths';
import type { SavedWord } from '../../api/types';
import { Button } from '../../components/Button';
import { ButtonLink } from '../../components/ButtonLink';
import { EmptyState } from '../../components/EmptyState';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { Notice } from '../../components/Notice';
import { PageHeader } from '../../components/PageHeader';
import { SearchField } from '../../components/SearchField';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { count } from '../../utils/format';
import { AppRoute } from '../../utils/routes';
import { matches } from '../../utils/search';
import styles from './WordsPage.module.css';
import { WordTable } from './WordTable';

export const WordsPage = () => {
  const { data, error, reload, setData } = useGet<SavedWord[]>(apiPaths.words);
  const { busy, error: changeError, run } = useAction();
  const [removed, setRemoved] = useState<SavedWord | null>(null);
  const undo = useRef<HTMLButtonElement>(null);
  // The pressed button is gone with its row. Not before busy ends: Undo is disabled until then.
  useEffect(() => {
    if (removed && !busy) undo.current?.focus();
  }, [removed, busy]);
  if (!data) return <LoadState error={error} onRetry={reload} />;

  const onRemove = (word: SavedWord) =>
    void run(async () => {
      await remove(apiPaths.word(word.id));
      setData(data.filter((w) => w !== word));
      setRemoved(word);
    });
  const onUndo = ({ lesson_id, word, reading }: SavedWord) =>
    void run(async () => {
      const saved = await post<SavedWord>(apiPaths.words, { lesson_id, word, reading });
      setData([saved, ...data]); // a new id and date, so it is the newest
      setRemoved(null);
    });

  return (
    <>
      <PageHeader title="Words" note={data.length > 0 && count(data.length, 'saved word')}>
        {data.length > 0 && (
          <ButtonLink to={API_ROOT + apiPaths.wordsExport} reloadDocument download>
            Export CSV for Anki
          </ButtonLink>
        )}
      </PageHeader>
      <ErrorText error={changeError} />
      {/* Always there, so that a screen reader notices the message. */}
      <div role="status">
        {removed && (
          <Notice>
            Removed <span lang="ja">{removed.word}</span>.{' '}
            <Button ref={undo} variant="link" busy={busy} onClick={() => onUndo(removed)}>
              Undo
            </Button>
          </Notice>
        )}
      </div>
      {data.length > 0 ? <Words words={data} disabled={busy} onRemove={onRemove} /> : <NoWords />}
    </>
  );
};

interface WordsProps {
  words: SavedWord[];
  disabled: boolean;
  onRemove: (word: SavedWord) => void;
}

const Words = ({ words, disabled, onRemove }: WordsProps) => {
  const [query, setQuery] = useState('');
  const found = words.filter((word) => matches(query, word.word, word.reading, word.meaning));
  return (
    <>
      <div className={styles.search}>
        <SearchField
          label="Search"
          placeholder="Word, reading or meaning"
          value={query}
          onChange={setQuery}
        />
      </div>
      {found.length > 0 ? (
        <WordTable key={query} words={found} disabled={disabled} onRemove={onRemove} />
      ) : (
        <section role="status">
          <p>No words match this search.</p>
          <Button onClick={() => setQuery('')}>Clear search</Button>
        </section>
      )}
      <ExportNote words={words} />
    </>
  );
};

const ExportNote = ({ words }: Pick<WordsProps, 'words'>) => {
  const fromDictionary = words.some((w) => w.meaning && w.meaning_source !== 'llm');
  return (
    <section className={styles.note}>
      <p>
        The CSV has three columns: word, reading and meaning. When you import it, pick a note type
        with three fields and match them to the columns. There are no flashcards in this app.
      </p>
      {fromDictionary && (
        <p>
          Some meanings are from JMdict by the Electronic Dictionary Research and Development Group,{' '}
          <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.
        </p>
      )}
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
