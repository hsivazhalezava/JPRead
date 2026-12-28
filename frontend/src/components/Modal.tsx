import { useId, type ReactNode, type RefObject } from 'react';
import { useDialog } from '../hooks/useDialog';
import styles from './Modal.module.css';

interface ModalProps {
  title: string;
  open: boolean;
  /** By default the first button or field. */
  initialFocus?: RefObject<HTMLElement | null>;
  onClose: () => void;
  /** With a button that closes it: it has none of its own. */
  children: ReactNode;
}

/** A question in the middle of the screen. For a form or a long text, use SidePanel. */
export const Modal = ({ title, open, initialFocus, onClose, children }: ModalProps) => {
  const dialog = useDialog(open, onClose, initialFocus);
  const titleId = useId();
  return (
    <dialog {...dialog} aria-labelledby={titleId} className={styles.modal}>
      <div className={styles.content}>
        <h2 id={titleId}>{title}</h2>
        {children}
      </div>
    </dialog>
  );
};
