import type { Settings } from '../../api/types';
import { Card } from '../../components/Card';
import { Meter } from '../../components/Meter';
import { formatDateTime } from '../../utils/format';
import styles from './SettingsPage.module.css';

interface BudgetSectionProps {
  settings: Pick<Settings, 'budget' | 'budget_resets_at' | 'mode'>;
}

export const BudgetSection = ({ settings }: BudgetSectionProps) => {
  const { budget, budget_resets_at: resetsAt, mode } = settings;
  return (
    <Card>
      <h2>AI budget today</h2>
      <p className={styles.hint}>
        Free-tier limits. They reset at <time dateTime={resetsAt}>{formatDateTime(resetsAt)}</time>.
        {mode === 'dev' && ' Dev mode: every step uses the cheaper model.'}
      </p>
      <ul className={styles.budget}>
        {budget.map((b) => (
          <li key={b.model}>
            <div className={styles.model}>
              <span>
                {b.model}{' '}
                <span className={styles.hint}>
                  ({b.roles.length > 0 ? b.roles.join(', ') : 'not used in this mode'})
                </span>
              </span>
              <strong>
                {b.remaining} of {b.limit} requests left
              </strong>
            </div>
            <Meter value={b.remaining} max={b.limit} />
          </li>
        ))}
      </ul>
    </Card>
  );
};
