import type { KnownGrammar } from '../../api/types';
import { PagedTable } from '../../components/PagedTable';
import { formatShortDate } from '../../utils/format';
import { FromLesson } from './FromLesson';
import { RemovableRow } from './RemovableRow';
import type { RemovableRows } from './useRemovable';
import styles from './WordsPage.module.css';

const PAGE = 11;
const COLUMNS = [
  { columnName: 'Pattern', className: styles.patternColumn },
  { columnName: 'From lesson' },
  { columnName: 'Marked', className: styles.savedColumn },
  { columnName: 'Remove', className: styles.removeColumn },
];

interface KnownGrammarTableProps {
  patterns: KnownGrammar[];
  rows: RemovableRows<KnownGrammar>;
}

export const KnownGrammarTable = ({ patterns, rows }: KnownGrammarTableProps) => {
  return (
    <PagedTable
      columns={COLUMNS}
      items={patterns}
      pageSize={PAGE}
      pagerLabel="Pattern pages"
      noun="patterns"
    >
      {(known) => (
        <RemovableRow key={known.id} item={known} name={known.pattern} rows={rows} columns={4}>
          <th scope="row" lang="ja" className={styles.word} title={known.pattern}>
            {known.pattern}
          </th>
          <td className={styles.lesson}>
            <FromLesson id={known.lesson_id} title={known.lesson_title} />
          </td>
          <td className={styles.saved}>{formatShortDate(known.known_at)}</td>
        </RemovableRow>
      )}
    </PagedTable>
  );
};
