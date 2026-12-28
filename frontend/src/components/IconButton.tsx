import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './IconButton.module.css';

interface IconButtonProps {
  /** Accessible name, also shown as a tooltip. */
  label: string;
  primary?: boolean;
  large?: boolean;
  /** Also makes it smaller, for the close button of a card or panel. */
  borderless?: boolean;
  disabled?: boolean;
  onClick: () => void;
  /** An icon, or a very short text. */
  children: ReactNode;
}

export const IconButton = ({
  label,
  primary = false,
  large = false,
  borderless = false,
  disabled = false,
  onClick,
  children,
}: IconButtonProps) => {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      className={classNames(
        styles.button,
        primary && styles.primary,
        large && styles.large,
        borderless && styles.quiet,
      )}
      onClick={onClick}
    >
      {children}
    </button>
  );
};
