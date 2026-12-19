import type { LLMCall } from '../../api/types';
import { Table } from '../../components/Table';
import { seconds } from '../../utils/format';

const OK = 'ok'; // outcome in llm_calls

interface PipelineRow {
  name: string;
  node: string | null; // as in llm_calls; null for steps that make no LLM request
  without: string; // what the step uses besides, or instead of, a model
}

const ROWS: PipelineRow[] = [
  { name: 'Pick article', node: 'curator', without: '' },
  { name: 'Topic check', node: 'content_check', without: '' },
  { name: 'Split', node: null, without: 'code' },
  { name: 'Simplify', node: 'simplifier', without: '' },
  { name: 'Fact check', node: null, without: 'code' },
  { name: 'Level check', node: 'grammar_check', without: 'code and word list' },
  { name: 'Fidelity check', node: 'fidelity_check', without: '' },
  { name: 'Translate', node: 'translator', without: '' },
  { name: 'Furigana', node: null, without: 'code' },
  { name: 'Audio', node: null, without: 'VOICEVOX' },
];

const total = (
  calls: LLMCall[],
  field: 'input_tokens' | 'output_tokens' | 'duration_ms',
): number => {
  return calls.reduce((sum, call) => sum + (call[field] ?? 0), 0);
};

interface RequestTableProps {
  calls: LLMCall[];
}

export const RequestTable = ({ calls }: RequestTableProps) => {
  return (
    <Table>
      <thead>
        <tr>
          <th scope="col">Step</th>
          <th scope="col">Uses</th>
          <th scope="col">Requests</th>
          <th scope="col">Failed</th>
          <th scope="col">Tokens in / out</th>
          <th scope="col">Time in requests</th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map((row) => {
          const own = row.node === null ? [] : calls.filter((call) => call.node === row.node);
          const models = new Set(own.map((call) => call.model));
          return (
            <tr key={row.name}>
              <th scope="row">{row.name}</th>
              <td>
                {[row.without, ...models].filter(Boolean).join(', ') || 'a model, not called'}
              </td>
              <RequestCells calls={own} />
            </tr>
          );
        })}
      </tbody>
      <tfoot>
        <tr>
          <th scope="row">Total</th>
          <td />
          <RequestCells calls={calls} />
        </tr>
      </tfoot>
    </Table>
  );
};

const RequestCells = ({ calls }: RequestTableProps) => {
  if (calls.length === 0) {
    return (
      <>
        <td>0</td>
        <td />
        <td />
        <td />
      </>
    );
  }
  return (
    <>
      <td>{calls.length}</td>
      <td>{calls.filter((call) => call.outcome !== OK).length}</td>
      <td>
        {total(calls, 'input_tokens')} / {total(calls, 'output_tokens')}
      </td>
      <td>{seconds(total(calls, 'duration_ms'))}</td>
    </>
  );
};
