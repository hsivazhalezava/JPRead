import { Link } from 'react-router';
import { remove } from '../../api/client';
import { API_ROOT, apiPaths } from '../../api/paths';
import type { SavedWord } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { Table } from '../../components/Table';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { count, formatDate } from '../../utils/format';
import { lessonRoute } from '../../utils/routes';

export const WordsPage = () => {
  const { data, error, reload, setData } = useGet<SavedWord[]>(apiPaths.words);
  const { busy, error: removeError, run } = useAction();
  if (!data) return <LoadState error={error} onRetry={reload} />;

  const onRemove = (word: SavedWord) =>
    void run(async () => {
      await remove(apiPaths.word(word.id));
      setData(data.filter((w) => w !== word));
    });

  return (
    <>
      <h1>Words</h1>
      <p role="status">{count(data.length, 'saved word')}</p>
      <ErrorText error={removeError} />
      {data.length > 0 ? (
        <>
          <WordTable words={data} disabled={busy} onRemove={onRemove} />
          <Export words={data} />
        </>
      ) : (
        <p>No words yet. Save them in the Read step of a lesson, from a word or the glossary.</p>
      )}
    </>
  );
};

interface WordTableProps {
  words: SavedWord[];
  disabled: boolean;
  onRemove: (word: SavedWord) => void;
}

const WordTable = ({ words, disabled, onRemove }: WordTableProps) => {
  return (
    <Table>
      <thead>
        <tr>
          <th scope="col">Word</th>
          <th scope="col">Reading</th>
          <th scope="col">Meaning</th>
          <th scope="col">From lesson</th>
          <th scope="col">Saved</th>
          <th scope="col">Remove</th>
        </tr>
      </thead>
      <tbody>
        {words.map((word) => (
          <tr key={word.id}>
            <th scope="row" lang="ja">
              {word.word}
            </th>
            <td lang="ja">{word.reading}</td>
            <td>{word.meaning ?? 'No meaning found'}</td>
            <td>
              <Link to={lessonRoute(word.lesson_id)} lang="ja">
                {word.lesson_title}
              </Link>
            </td>
            <td>{formatDate(word.saved_at)}</td>
            <td>
              <Button
                variant="link"
                aria-label={`Remove ${word.word}`}
                disabled={disabled}
                onClick={() => onRemove(word)}
              >
                Remove
              </Button>
            </td>
          </tr>
        ))}
      </tbody>
    </Table>
  );
};

const Export = ({ words }: Pick<WordTableProps, 'words'>) => {
  const fromDictionary = words.some((w) => w.meaning && w.meaning_source !== 'llm');
  return (
    <section>
      <h2>Export</h2>
      <p>
        <a href={API_ROOT + apiPaths.wordsExport} download>
          Export CSV for Anki
        </a>
      </p>
      <p>
        One row per word: word, reading, meaning. When you import it, pick a note type with three
        fields and match them to the columns. There are no flashcards in this app.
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
