import { useState, type ReactNode } from 'react';
import { Pager } from './Pager';
import { pageOf } from './pages';
import { Table } from './Table';

interface Column {
  columnName?: string;
  /** For screen readers, if the column has no visible name. */
  ariaColumnName?: string;
  className?: string;
}

interface PagedTableProps<T> {
  columns: readonly Column[];
  items: T[];
  pageSize: number;
  pagerLabel: string;
  /** Plural, as in "1-11 of 30 words". */
  noun: string;
  compact?: boolean;
  children: (item: T) => ReactNode;
}

export const PagedTable = <T,>({
  columns,
  items,
  pageSize,
  pagerLabel,
  noun,
  compact,
  children,
}: PagedTableProps<T>) => {
  const [wanted, setPage] = useState(0);
  const { rows, page } = pageOf(items, wanted, pageSize);
  return (
    <>
      <Table fixedColumnWidths compact={compact}>
        <thead>
          <tr>
            {columns.map(({ columnName, ariaColumnName, className }) => (
              <th
                key={columnName ?? ariaColumnName}
                scope="col"
                aria-label={ariaColumnName}
                className={className}
              >
                {columnName}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{rows.map((item) => children(item))}</tbody>
      </Table>
      <Pager
        label={pagerLabel}
        noun={noun}
        total={items.length}
        size={pageSize}
        page={page}
        onPageChange={setPage}
      />
    </>
  );
};
