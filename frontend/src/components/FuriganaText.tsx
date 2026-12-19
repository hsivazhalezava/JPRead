import type { ReactNode } from 'react';
import { classNames } from '../utils/classNames';
import styles from './FuriganaText.module.css';

interface FuriganaTextProps {
  furigana: boolean;
  className?: string;
  children: ReactNode;
}

/** A Japanese paragraph whose furigana can be switched off. */
export const FuriganaText = ({ furigana, className, children }: FuriganaTextProps) => {
  return (
    <p lang="ja" className={classNames(styles.text, !furigana && styles.noFurigana, className)}>
      {children}
    </p>
  );
};
