import { Link, type LinkProps } from 'react-router';
import { classNames } from '../utils/classNames';
import styles from './Button.module.css';

interface ButtonLinkProps extends Omit<LinkProps, 'className'> {
  variant?: 'primary' | 'secondary';
}

/** A link that looks like a button. Give it reloadDocument for an address outside the app. */
export const ButtonLink = ({ variant = 'secondary', ...rest }: ButtonLinkProps) => {
  return <Link className={classNames(styles.button, styles[variant], styles.anchor)} {...rest} />;
};
