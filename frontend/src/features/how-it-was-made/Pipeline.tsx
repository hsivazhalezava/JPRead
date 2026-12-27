import { Source, type Making } from '../../api/types';
import { BookGraph, Graph } from './Graph';
import { allSteps, firstToShow, type MadeSteps } from './making';
import styles from './Pipeline.module.css';
import { StepDetails } from './StepDetails';

interface PipelineProps {
  making: Making;
  made: MadeSteps;
  /** Id of a step. Null until one is selected. */
  selected: string | null;
  onSelect: (id: string) => void;
  onOpenDraft: (number: number) => void;
}

/** The graph, with the details of the selected step below it. */
export const Pipeline = ({ making, made, selected, onSelect, onOpenDraft }: PipelineProps) => {
  const step = allSteps(made).find(({ id }) => id === selected) ?? firstToShow(made);
  const isBook = making.run.source === Source.TADOKU;
  return (
    <div className={styles.pipeline}>
      {isBook ? (
        <BookGraph made={made} selected={step?.id} onSelect={onSelect} />
      ) : (
        <Graph
          making={making}
          made={made}
          selected={step?.id}
          onSelect={onSelect}
          onOpenDraft={onOpenDraft}
        />
      )}
      <p className={styles.hint}>
        {isBook
          ? 'A Tadoku book is shown unmodified, so no language model was used.'
          : 'Solid line: the path this lesson took. Dashed: a path it did not take. Select a step to see it below, or a draft to open it. Tab and Enter work too.'}
      </p>
      {step && <StepDetails step={step} making={making} onOpenDraft={onOpenDraft} />}
    </div>
  );
};
