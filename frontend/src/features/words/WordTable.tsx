import { useState } from 'react';
import { Link } from 'react-router';
import type { SavedWord } from '../../api/types';
import { Button } from '../../components/Button';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { formatShortDate } from '../../utils/format';
import { lessonRoute } from '../../utils/routes';
import styles from './WordsPage.module.css';

const PAGE = 11;

interface WordTableProps {
  words: SavedWord[];
  disabled: boolean;
  onRemove: (word: SavedWord) => void;
}

/** Give it the search as key, so that other words start at the first page. */
export const WordTable = ({ words, disabled, onRemove }: WordTableProps) => {
  const [wanted, setPage] = useState(0);
  const { rows, page } = pageOf(words, wanted, PAGE);
  return (
    <>
      <Table fixed>
        <thead>
          <tr>
            <th scope="col" className={styles.wordColumn}>
              Word
            </th>
            <th scope="col" className={styles.readingColumn}>
              Reading
            </th>
            <th scope="col" className={styles.meaningColumn}>
              Meaning
            </th>
            <th scope="col">From lesson</th>
            <th scope="col" className={styles.savedColumn}>
              Saved
            </th>
            <th scope="col" className={styles.removeColumn}>
              Remove
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((word) => (
            <tr key={word.id}>
              <th scope="row" lang="ja" className={styles.word}>
                {word.word}
              </th>
              <td lang="ja">{word.reading}</td>
              <td>{word.meaning ?? 'No meaning found'}</td>
              <td className={styles.lesson}>
                <Link to={lessonRoute(word.lesson_id)} lang="ja">
                  {word.lesson_title}
                </Link>
              </td>
              <td className={styles.saved}>{formatShortDate(word.saved_at)}</td>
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
      <Pager
        label="Word pages"
        noun="words"
        total={words.length}
        size={PAGE}
        page={page}
        onPageChange={setPage}
      />
    </>
  );
};
