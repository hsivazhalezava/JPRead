import type { ComponentProps } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Card.module.css';

interface CardProps extends ComponentProps<'section'> {
  /** Colours the left edge. */
  tone?: 'neutral' | 'warn' | 'bad';
  padding?: 'none' | 'small' | 'medium' | 'large';
}

export const Card = ({ tone = 'neutral', padding = 'medium', className, ...rest }: CardProps) => {
  return (
    <section
      className={classNames(styles.card, styles[tone], styles[padding], className)}
      {...rest}
    />
  );
};
