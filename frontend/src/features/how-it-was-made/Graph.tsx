import type { Making } from '../../api/types';
import { classNames } from '../../utils/classNames';
import { draftStatus, missingDraft } from './drafts';
import styles from './Graph.module.css';
import { GRAPH_WIDTH, graphEdges, type Edge } from './graphEdges';
import { sentBack, type DraftRow, type MadeStep, type MadeSteps } from './making';
import { StepNode } from './StepNode';

interface Selection {
  /** Id of the step whose details are shown. */
  selected: string | undefined;
  onSelect: (id: string) => void;
}

interface GraphProps extends Selection {
  making: Making;
  made: MadeSteps;
  onOpenDraft: (number: number) => void;
}

/** The steps of a run in the order they went, with a row for each draft. */
export const Graph = ({ making, made, onOpenDraft, ...selection }: GraphProps) => {
  const { rows } = made;
  const noDrafts = making.run.target_level === 'N1';
  const rowCount = noDrafts ? 0 : Math.max(making.max_drafts, rows.length);
  return (
    <div className={styles.frame}>
      <div className={styles.graph}>
        <Edges edges={graphEdges(made, rowCount)} />
        <StepList label="Before the drafts" steps={made.before} {...selection} />
        <div className={styles.loop}>
          <h2>
            Simplify and check{' '}
            <span>{noDrafts ? 'skipped at N1' : `one row per draft, at most ${rowCount}`}</span>
          </h2>
          <ol aria-label="Drafts" className={styles.rows}>
            {noDrafts && (
              <li className={classNames(styles.empty, styles.skipped)}>
                Skipped at N1: the original text is used as it is, so there are no drafts and no
                checks.
              </li>
            )}
            {rows.map((row, i) => (
              <Row
                key={row.number}
                row={row}
                isLast={i === rows.length - 1}
                onOpen={onOpenDraft}
                {...selection}
              />
            ))}
            {Array.from({ length: rowCount - rows.length }, (_, i) => rows.length + i + 1).map(
              (number) => (
                <li key={number} className={styles.empty}>
                  {missingDraft(number, making)}
                </li>
              ),
            )}
          </ol>
        </div>
        <StepList label="After the drafts" steps={made.after} {...selection} />
      </div>
    </div>
  );
};

interface StepListProps extends Selection {
  label: string;
  steps: MadeStep[];
}

const StepList = ({ label, steps, selected, onSelect }: StepListProps) => {
  return (
    <ol aria-label={label} className={styles.column}>
      {steps.map((step) => (
        <li key={step.id}>
          <StepNode step={step} selected={step.id === selected} onSelect={onSelect} />
        </li>
      ))}
    </ol>
  );
};

/** A Tadoku book has only these steps, and no drafts. */
export const BookGraph = ({ made, ...selection }: Selection & { made: MadeSteps }) => {
  return (
    <div className={styles.book}>
      <StepList label="Steps" steps={made.before} {...selection} />
    </div>
  );
};

interface RowProps extends Selection {
  row: DraftRow;
  isLast: boolean;
  onOpen: (number: number) => void;
}

const Row = ({ row, isLast, onOpen, selected, onSelect }: RowProps) => {
  const { number, draft, steps } = row;
  const { short, tone } = draftStatus(row);
  const back = isLast ? null : sentBack(row);
  const label = (
    <>
      <strong>Draft {number}</strong>
      <span>{short}</span>
    </>
  );
  return (
    <li className={styles.row}>
      {draft ? (
        <button
          type="button"
          aria-label={`Open draft ${number}: ${short}`}
          className={classNames(styles.draft, styles[tone])}
          onClick={() => onOpen(number)}
        >
          {label}
        </button>
      ) : (
        <div className={classNames(styles.draft, styles[tone])}>{label}</div>
      )}
      {steps.map((step) => (
        <StepNode key={step.id} step={step} selected={step.id === selected} onSelect={onSelect} />
      ))}
      {back && (
        <p className={styles.reason}>
          <span>{back.text}</span>
        </p>
      )}
    </li>
  );
};

interface EdgesProps {
  edges: Edge[];
}

const ARROWS = ['taken', 'notTaken', 'back'] as const;

/** Says nothing that the states of the steps do not say. */
const Edges = ({ edges }: EdgesProps) => {
  return (
    <svg aria-hidden="true" className={styles.edges}>
      <defs>
        {ARROWS.map((kind) => (
          <marker
            key={kind}
            id={`arrow-${kind}`}
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="7"
            markerHeight="7"
            orient="auto"
          >
            <path d="M0 0 L10 5 L0 10 z" className={styles[`${kind}Arrow`]} />
          </marker>
        ))}
      </defs>
      {edges.map((edge) => (
        <EdgeLine key={edge.id} edge={edge} />
      ))}
    </svg>
  );
};

const across = (x: number) => `${(x / GRAPH_WIDTH) * 100}%`;
const down = (y: number) => `${y / 16}rem`;

/** One line per part, because a path cannot have widths in percent. */
const EdgeLine = ({ edge: { points, kind } }: { edge: Edge }) => {
  const ends = points.slice(1);
  return ends.map(([x2, y2], i) => {
    const [x1, y1] = points[i] ?? [x2, y2];
    return (
      <line
        key={i}
        x1={across(x1)}
        y1={down(y1)}
        x2={across(x2)}
        y2={down(y2)}
        markerEnd={i === ends.length - 1 ? `url(#arrow-${kind})` : undefined}
        className={styles[kind]}
      />
    );
  });
};
