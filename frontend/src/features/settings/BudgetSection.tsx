import type { Settings } from '../../api/types';
import { Card } from '../../components/Card';
import { Meter } from '../../components/Meter';
import { formatDateTime } from '../../utils/format';
import styles from './SettingsPage.module.css';

interface BudgetSectionProps {
  settings: Pick<Settings, 'budget' | 'budget_resets_at' | 'profile'>;
}

const stepNames = (steps: string[]) => steps.join(', ').replaceAll('_', ' ');

export const BudgetSection = ({ settings }: BudgetSectionProps) => {
  const { budget, budget_resets_at: resetsAt, profile } = settings;
  return (
    <Card>
      <h2>AI requests today</h2>
      <p className={styles.hint}>
        The daily limits reset at <time dateTime={resetsAt}>{formatDateTime(resetsAt)}</time>.
        {profile === 'lite' &&
          ' Lite profile: every step uses the cheaper model, except the grammar check while its model has enough requests left.'}
      </p>
      <ul className={styles.budget}>
        {budget.map((b) => (
          <li key={b.model}>
            <div className={styles.model}>
              <span>
                {b.model}{' '}
                <span className={styles.hint}>
                  ({b.steps.length > 0 ? stepNames(b.steps) : 'not used in this profile'})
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
