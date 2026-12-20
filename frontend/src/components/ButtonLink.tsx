import { Link, type LinkProps } from 'react-router';
import { classNames } from '../utils/classNames';
import styles from './Button.module.css';

interface ButtonLinkProps extends Omit<LinkProps, 'className'> {
  variant?: 'primary' | 'secondary';
  small?: boolean;
  className?: string;
}

/** A link that looks like a button. Give it reloadDocument for an address outside the app. */
export const ButtonLink = ({
  variant = 'secondary',
  small = false,
  className,
  ...rest
}: ButtonLinkProps) => {
  return (
    <Link
      className={classNames(
        styles.button,
        styles[variant],
        small && styles.small,
        styles.anchor,
        className,
      )}
      {...rest}
    />
  );
};
