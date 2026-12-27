import { useEffect, useId, useRef, type ReactNode } from 'react';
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
  const button = useRef<HTMLButtonElement>(null);
  const pressed = useRef(false);
  // The pressed button is gone or was disabled. Not before busy ends: until then the new one is
  // disabled too.
  useEffect(() => {
    if (!pressed.current || busy) return;
    pressed.current = false;
    button.current?.focus();
  }, [busy]);
  const press = (action: (item: T) => void) => {
    pressed.current = true;
    action(item);
  };

  if (isRemoved(item)) {
    return (
      <tr className={classNames(styles.row, styles.removed)}>
        <td colSpan={columns - 1}>
          <span id={messageId}>
            Removed <span lang="ja">{name}</span>.
          </span>
        </td>
        <td>
          <Button
            ref={button}
            variant="link"
            aria-describedby={messageId}
            disabled={busy}
            onClick={() => press(onUndo)}
          >
            Undo
          </Button>
        </td>
      </tr>
    );
  }
  return (
    <tr className={styles.row}>
      {children}
      <td>
        <Button
          ref={button}
          variant="link"
          aria-label={`Remove ${name}`}
          disabled={busy}
          onClick={() => press(onRemove)}
        >
          Remove
        </Button>
      </td>
    </tr>
  );
};
