import type { LLMCall, Making } from '../../api/types';
import { Table } from '../../components/Table';
import { formatNumber, seconds } from '../../utils/format';
import { failedCalls, modelsOf, stepNamesOf, total, totalTokens } from './making';
import styles from './Requests.module.css';
import { ViewHeader } from './ViewHeader';

interface RequestsProps {
  making: Making;
}

export const Requests = ({ making }: RequestsProps) => {
  const { llm_calls: calls } = making;
  return (
    <div className={styles.requests}>
      <ViewHeader title="Requests and tokens" meta="Per model, in this run" />
      <Table>
        <thead>
          <tr>
            <th scope="col">Model</th>
            <th scope="col">Steps</th>
            <th scope="col">Requests</th>
            <th scope="col">Time in requests</th>
            <th scope="col">Tokens</th>
          </tr>
        </thead>
        <tbody>
          {modelsOf(calls).map((model) => {
            const own = calls.filter((call) => call.model === model);
            return (
              <tr key={model}>
                <th scope="row">{model}</th>
                <td>{stepNamesOf(making, own).join(', ')}</td>
                <Numbers calls={own} />
              </tr>
            );
          })}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Total</th>
            <td />
            <Numbers calls={calls} />
          </tr>
        </tfoot>
      </Table>
      <p>Steps that use code or VOICEVOX make no model requests.</p>
    </div>
  );
};

interface NumbersProps {
  calls: LLMCall[];
}

const Numbers = ({ calls }: NumbersProps) => {
  const failed = failedCalls(calls);
  return (
    <>
      <td>
        {calls.length}
        {failed > 0 && ` (${failed} failed)`}
      </td>
      <td>{seconds(total(calls, 'duration_ms'))}</td>
      <td>{formatNumber(totalTokens(calls))}</td>
    </>
  );
};
