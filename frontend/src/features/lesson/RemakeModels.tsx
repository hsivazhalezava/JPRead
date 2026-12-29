import type { Level, Source } from '../../api/types';
import { Chip } from '../../components/Chip';
import { Table } from '../../components/Table';
import { modelStepOf, pipelineOf } from '../../utils/pipeline';
import styles from './RemakePanel.module.css';

/** Model ids by step, as the API names the steps. */
type Models = Record<string, string>;

interface RemakeModelsProps {
  source: Source;
  /** The level of the remake. At N1 fewer steps run. */
  level: Level;
  models: Models;
  /** The target of the lesson as it is. */
  madeAt: Level;
  madeWith: Models;
}

/** The models of each step, those of the lesson next to those of the remake. */
export const RemakeModels = ({ source, level, models, madeAt, madeWith }: RemakeModelsProps) => {
  const steps = pipelineOf({ source, target_level: level }).filter((step) => {
    const name = modelStepOf(step.node);
    return name in models || name in madeWith;
  });
  const wasRun = new Set(pipelineOf({ source, target_level: madeAt }).map((step) => step.node));
  return (
    <Table fixedColumnWidths compact>
      <thead>
        <tr>
          <th scope="col">Step</th>
          <th scope="col">This lesson was made with</th>
          <th scope="col">Configured now</th>
        </tr>
      </thead>
      <tbody>
        {steps.map(({ node, name }) => {
          const now = models[modelStepOf(node)];
          const before = madeWith[modelStepOf(node)] ?? 'Not known';
          const isChanged = wasRun.has(node) && before !== now && now !== undefined;
          return (
            <tr key={node}>
              <td>{name}</td>
              <td>{wasRun.has(node) ? before : `Not used at ${madeAt}`}</td>
              <td>
                <span className={styles.model}>
                  {now ?? '-'}
                  {isChanged && <Chip tone="accent">changed</Chip>}
                </span>
              </td>
            </tr>
          );
        })}
      </tbody>
    </Table>
  );
};
