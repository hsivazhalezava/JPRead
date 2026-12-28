import { Link, type LinkProps } from 'react-router';
import { classNames } from '../utils/classNames';
import styles from './Button.module.css';

interface ButtonLinkProps extends Omit<LinkProps, 'className'> {
  variant?: 'primary' | 'secondary';
  size?: 'small' | 'medium';
  fullWidth?: boolean;
  className?: string;
}

/** A link that looks like a button. Give it reloadDocument for an address outside the app. */
export const ButtonLink = ({
  variant = 'secondary',
  size = 'medium',
  fullWidth = false,
  className,
  ...rest
}: ButtonLinkProps) => {
  return (
    <Link
      className={classNames(
        styles.button,
        styles[variant],
        styles[size],
        fullWidth && styles.fullWidth,
        styles.anchor,
        className,
      )}
      {...rest}
    />
  );
};
