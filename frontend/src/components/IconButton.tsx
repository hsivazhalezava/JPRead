import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './IconButton.module.css';

interface IconButtonProps {
  /** Accessible name, also shown as a tooltip. */
  label: string;
  /** Quiet and danger have no border. */
  variant?: 'primary' | 'secondary' | 'quiet' | 'danger';
  size?: 'small' | 'medium' | 'large';
  /** For the player. */
  round?: boolean;
  disabled?: boolean;
  onClick: () => void;
  /** An icon, or a very short text. */
  children: ReactNode;
}

export const IconButton = ({
  label,
  variant = 'secondary',
  size = 'medium',
  round = false,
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
      className={classNames(styles.button, styles[variant], styles[size], round && styles.round)}
      onClick={onClick}
    >
      {children}
    </button>
  );
};
