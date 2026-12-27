import { useState } from 'react';
import type { KnownGrammar } from '../../api/types';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { formatShortDate } from '../../utils/format';
import { FromLesson } from './FromLesson';
import { RemovableRow } from './RemovableRow';
import type { RemovableRows } from './useRemovable';
import styles from './WordsPage.module.css';

const PAGE = 11;

interface KnownGrammarTableProps {
  patterns: KnownGrammar[];
  rows: RemovableRows<KnownGrammar>;
}

export const KnownGrammarTable = ({ patterns, rows }: KnownGrammarTableProps) => {
  const [wanted, setPage] = useState(0);
  const { rows: shown, page } = pageOf(patterns, wanted, PAGE);
  return (
    <>
      <Table fixed>
        <thead>
          <tr>
            <th scope="col" className={styles.patternColumn}>
              Pattern
            </th>
            <th scope="col">From lesson</th>
            <th scope="col" className={styles.savedColumn}>
              Marked
            </th>
            <th scope="col" className={styles.removeColumn}>
              Remove
            </th>
          </tr>
        </thead>
        <tbody>
          {shown.map((known) => (
            <RemovableRow key={known.id} item={known} name={known.pattern} rows={rows} columns={4}>
              <th scope="row" lang="ja" className={styles.word} title={known.pattern}>
                {known.pattern}
              </th>
              <td className={styles.lesson}>
                <FromLesson id={known.lesson_id} title={known.lesson_title} />
              </td>
              <td className={styles.saved}>{formatShortDate(known.known_at)}</td>
            </RemovableRow>
          ))}
        </tbody>
      </Table>
      <Pager
        label="Pattern pages"
        noun="patterns"
        total={patterns.length}
        size={PAGE}
        page={page}
        onPageChange={setPage}
      />
    </>
  );
};
