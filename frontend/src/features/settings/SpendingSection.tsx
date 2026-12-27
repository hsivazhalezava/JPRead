import { useState } from 'react';
import type { Settings } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Field } from '../../components/Field';
import { Meter } from '../../components/Meter';
import { euros, formatDateTime } from '../../utils/format';
import styles from './SettingsPage.module.css';

interface SpendingSectionProps {
  spending: Settings['spending'];
  disabled: boolean;
  onLimitChange: (limit: number) => void;
}

export const SpendingSection = ({ spending, disabled, onLimitChange }: SpendingSectionProps) => {
  const { spent, limit, resets_at: resetsAt } = spending;
  const [text, setText] = useState(String(limit));
  const left = Math.max(limit - spent, 0);
  const wanted = Number(text);
  return (
    <Card>
      <h2>AI spending this month</h2>
      <p className={styles.hint}>
        Counted by this app at list prices for the main profile. The lite profile is taken to run on
        Google&apos;s free tier and adds nothing. It starts again at{' '}
        <time dateTime={resetsAt}>{formatDateTime(resetsAt)}</time>.
      </p>
      <div className={styles.model}>
        <span>{euros(spent)} spent</span>
        <strong>
          {euros(left)} of {euros(limit)} left
        </strong>
      </div>
      <Meter value={left} max={limit} />
      <form
        className={styles.limit}
        onSubmit={(event) => {
          event.preventDefault();
          onLimitChange(wanted);
        }}
      >
        <Field
          label="Monthly limit in EUR"
          hint="A request that could go over the limit is not sent, and the lesson is paused. So a small part of the limit can stay unused."
        >
          {(control) => (
            <div className={styles.limitRow}>
              <input
                {...control}
                type="number"
                min={0}
                max={1000}
                step="0.01"
                required
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
              <Button type="submit" disabled={disabled || (text !== '' && wanted === limit)}>
                Save limit
              </Button>
            </div>
          )}
        </Field>
      </form>
    </Card>
  );
};
