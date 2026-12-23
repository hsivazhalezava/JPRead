import { useState } from 'react';
import { Link } from 'react-router';
import type { KnownGrammar } from '../../api/types';
import { Button } from '../../components/Button';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { formatShortDate } from '../../utils/format';
import { lessonRoute } from '../../utils/routes';
import styles from './WordsPage.module.css';

const PAGE = 11;

interface KnownGrammarTableProps {
  patterns: KnownGrammar[];
  disabled: boolean;
  onRemove: (pattern: KnownGrammar) => void;
}

export const KnownGrammarTable = ({ patterns, disabled, onRemove }: KnownGrammarTableProps) => {
  const [wanted, setPage] = useState(0);
  const { rows, page } = pageOf(patterns, wanted, PAGE);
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
          {rows.map((known) => (
            <tr key={known.id}>
              <th scope="row" lang="ja" className={styles.word}>
                {known.pattern}
              </th>
              <td className={styles.lesson}>
                <Link to={lessonRoute(known.lesson_id)} lang="ja">
                  {known.lesson_title}
                </Link>
              </td>
              <td className={styles.saved}>{formatShortDate(known.known_at)}</td>
              <td>
                <Button
                  variant="link"
                  aria-label={`Remove ${known.pattern}`}
                  disabled={disabled}
                  onClick={() => onRemove(known)}
                >
                  Remove
                </Button>
              </td>
            </tr>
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
