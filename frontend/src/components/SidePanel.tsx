import { useId, type ReactNode } from 'react';
import { useDialog } from '../hooks/useDialog';
import { CloseIcon } from './CloseIcon';
import { IconButton } from './IconButton';
import styles from './SidePanel.module.css';

interface SidePanelProps {
  title: string;
  note?: ReactNode;
  open: boolean;
  onClose: () => void;
  /** Stays mounted while the panel is closed, so that typed text is not lost. */
  children: ReactNode;
}

/** Over the page, from the right. Escape, the button or a press outside closes it. */
export const SidePanel = ({ title, note, open, onClose, children }: SidePanelProps) => {
  const dialog = useDialog(open, onClose);
  const titleId = useId();
  return (
    <dialog {...dialog} aria-labelledby={titleId} className={styles.panel}>
      <div className={styles.content}>
        <header className={styles.header}>
          <div>
            <h2 id={titleId}>{title}</h2>
            {note && <p className={styles.note}>{note}</p>}
          </div>
          <IconButton label="Close" onClick={onClose}>
            <CloseIcon />
          </IconButton>
        </header>
        <div className={styles.body}>{children}</div>
      </div>
    </dialog>
  );
};
