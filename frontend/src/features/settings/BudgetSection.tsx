import type { Settings } from '../../api/types';
import { Table } from '../../components/Table';
import { formatDateTime } from '../../utils/format';

interface BudgetSectionProps {
  settings: Pick<Settings, 'budget' | 'budget_resets_at' | 'mode'>;
}

export const BudgetSection = ({ settings }: BudgetSectionProps) => {
  const { budget, budget_resets_at: resetsAt, mode } = settings;
  return (
    <section>
      <h2>AI requests today</h2>
      <Table>
        <thead>
          <tr>
            <th scope="col">Model</th>
            <th scope="col">Used for</th>
            <th scope="col">Left today</th>
          </tr>
        </thead>
        <tbody>
          {budget.map((b) => (
            <tr key={b.model}>
              <th scope="row">{b.model}</th>
              <td>{b.roles.length > 0 ? b.roles.join(', ') : 'not used in this mode'}</td>
              <td>
                {b.remaining} of {b.limit}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
      <p>
        Resets at <time dateTime={resetsAt}>{formatDateTime(resetsAt)}</time>.
      </p>
      {mode === 'dev' && <p>Dev mode: every step uses the cheaper model.</p>}
    </section>
  );
};
