import type { ComponentProps } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Card.module.css';

export const Card = ({ className, ...rest }: ComponentProps<'section'>) => {
  return <section className={classNames(styles.card, className)} {...rest} />;
};
