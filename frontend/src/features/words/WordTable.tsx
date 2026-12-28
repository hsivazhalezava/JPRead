import type { WordEntry } from '../../api/types';
import { PagedTable } from '../../components/PagedTable';
import { formatShortDate } from '../../utils/format';
import { FromLesson } from './FromLesson';
import { RemovableRow } from './RemovableRow';
import type { RemovableRows } from './useRemovable';
import styles from './WordsPage.module.css';

const PAGE = 11;

export interface WordTableProps<T extends WordEntry> {
  words: T[];
  dateLabel: string;
  dateOf: (word: T) => string;
  rows: RemovableRows<T>;
}

/** Pass the search as `key`, to go back to page 1 when it changes. */
export const WordTable = <T extends WordEntry>({
  words,
  dateLabel,
  dateOf,
  rows,
}: WordTableProps<T>) => {
  const columns = [
    { columnName: 'Word', className: styles.wordColumn },
    { columnName: 'Reading', className: styles.readingColumn },
    { columnName: 'Meaning' },
    { columnName: 'From lesson', className: styles.lessonColumn },
    { columnName: dateLabel, className: styles.savedColumn },
    { columnName: 'Remove', className: styles.removeColumn },
  ];
  return (
    <PagedTable
      columns={columns}
      items={words}
      pageSize={PAGE}
      pagerLabel="Word pages"
      noun="words"
    >
      {(word) => (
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
      )}
    </PagedTable>
  );
};
