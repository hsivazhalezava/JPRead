import { useId, type ReactNode } from 'react';
import { Button } from '../../components/Button';
import { classNames } from '../../utils/classNames';
import type { RemovableRows } from './useRemovable';
import styles from './WordsPage.module.css';

interface RemovableRowProps<T extends { id: number }> {
  item: T;
  /** The word or pattern, in Japanese. */
  name: string;
  rows: RemovableRows<T>;
  /** Of the table, with the one for Remove. */
  columns: number;
  /** The other cells. */
  children: ReactNode;
}

/** A row with Remove at its end. Once removed, it only says so, with Undo where Remove was. */
export const RemovableRow = <T extends { id: number }>({
  item,
  name,
  rows,
  columns,
  children,
}: RemovableRowProps<T>) => {
  const { busy, isRemoved, onRemove, onUndo } = rows;
  const messageId = useId();
  const removed = isRemoved(item);
  const press = () => {
    if (busy) return;
    if (removed) onUndo(item);
    else onRemove(item);
  };

  return (
    <tr className={classNames(styles.row, removed && styles.removed)}>
      {removed ? (
        <td colSpan={columns - 1}>
          <span id={messageId}>
            Removed <span lang="ja">{name}</span>.
          </span>
        </td>
      ) : (
        children
      )}
      <td>
        {/* The same button for both, and not `disabled` while busy, so that it keeps the focus. */}
        <Button
          variant="link"
          aria-label={removed ? undefined : `Remove ${name}`}
          aria-describedby={removed ? messageId : undefined}
          aria-disabled={busy || undefined}
          onClick={press}
        >
          {removed ? 'Undo' : 'Remove'}
        </Button>
      </td>
    </tr>
  );
};
