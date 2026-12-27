import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Chip.module.css';

export type ChipTone = 'neutral' | 'accent' | 'warn' | 'ok' | 'bad' | 'dashed' | 'quiet';

interface ChipProps {
  tone?: ChipTone;
  /** With a border, for a status. */
  outlined?: boolean;
  children: ReactNode;
}

/** A short label. The words must say it all: the colour is only a help. */
export const Chip = ({ tone = 'neutral', outlined = false, children }: ChipProps) => {
  return (
    <span className={classNames(styles.chip, styles[tone], outlined && styles.outlined)}>
      {children}
    </span>
  );
};
