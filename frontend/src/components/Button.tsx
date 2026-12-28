import type { ComponentProps } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Button.module.css';

interface ButtonProps extends ComponentProps<'button'> {
  variant?: 'primary' | 'secondary' | 'danger' | 'link';
  size?: 'small' | 'medium';
  fullWidth?: boolean;
  /** Its request is running: it cannot be pressed again. */
  busy?: boolean;
}

export const Button = ({
  variant = 'secondary',
  size = 'medium',
  fullWidth = false,
  busy = false,
  disabled = false,
  type = 'button',
  className,
  ...rest
}: ButtonProps) => {
  return (
    <button
      type={type}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={classNames(
        styles.button,
        styles[variant],
        styles[size],
        fullWidth && styles.fullWidth,
        className,
      )}
      {...rest}
    />
  );
};
