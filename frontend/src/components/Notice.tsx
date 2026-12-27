import type { ComponentProps } from 'react';
import { classNames } from '../utils/classNames';
import styles from './Notice.module.css';

interface NoticeProps extends ComponentProps<'div'> {
  tone?: 'neutral' | 'accent' | 'warn' | 'ok' | 'bad';
}

/** A message in a box. Give it role="alert" or "status" if it appears after the page has loaded. */
export const Notice = ({ tone = 'neutral', className, ...rest }: NoticeProps) => {
  return <div className={classNames(styles.notice, styles[tone], className)} {...rest} />;
};
