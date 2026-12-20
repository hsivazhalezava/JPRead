import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Chip.module.css';

export type ChipTone = 'neutral' | 'accent' | 'warn' | 'ok' | 'bad' | 'dashed';

interface ChipProps {
  tone?: ChipTone;
  children: ReactNode;
}

/** A short label. The words must say it all: the colour is only a help. */
export const Chip = ({ tone = 'neutral', children }: ChipProps) => {
  return <span className={classNames(styles.chip, styles[tone])}>{children}</span>;
};
