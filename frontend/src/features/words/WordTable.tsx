import { useState } from 'react';
import type { WordEntry } from '../../api/types';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { formatShortDate } from '../../utils/format';
import { FromLesson } from './FromLesson';
import { RemovableRow } from './RemovableRow';
import type { RemovableRows } from './useRemovable';
import styles from './WordsPage.module.css';

const PAGE = 11;

export interface WordTableProps<T extends WordEntry> {
  words: T[];
  /** Name of the date column. */
  dateLabel: string;
  dateOf: (word: T) => string;
  rows: RemovableRows<T>;
}

/** Give it the search as key, so that other words start at the first page. */
export const WordTable = <T extends WordEntry>({
  words,
  dateLabel,
  dateOf,
  rows,
}: WordTableProps<T>) => {
  const [wanted, setPage] = useState(0);
  const { rows: shown, page } = pageOf(words, wanted, PAGE);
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
            <th scope="col">Meaning</th>
            <th scope="col" className={styles.lessonColumn}>
              From lesson
            </th>
            <th scope="col" className={styles.savedColumn}>
              {dateLabel}
            </th>
            <th scope="col" className={styles.removeColumn}>
              Remove
            </th>
          </tr>
        </thead>
        <tbody>
          {shown.map((word) => (
            <RemovableRow key={word.id} item={word} name={word.word} rows={rows} columns={6}>
              <th scope="row" lang="ja" className={styles.word} title={word.word}>
                {word.word}
              </th>
              <td lang="ja" className={styles.line} title={word.reading}>
                {word.reading}
              </td>
              <td className={styles.line} title={word.meaning ?? undefined}>
                {word.meaning ?? 'No meaning found'}
              </td>
              <td className={styles.lesson}>
                <FromLesson id={word.lesson_id} title={word.lesson_title} />
              </td>
              <td className={styles.saved}>{formatShortDate(dateOf(word))}</td>
            </RemovableRow>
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
