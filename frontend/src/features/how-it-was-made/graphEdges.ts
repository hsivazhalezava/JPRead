import { sentBack, type DraftRow, type MadeStep, type MadeSteps } from './making';

/**
 * Lines of the graph. The boxes are placed by Graph.module.css: a size that changes there must
 * change here too. Widths are parts of GRAPH_WIDTH, because the graph gets narrower with the
 * window. Heights are in 1/16 rem.
 */
const NODE = { width: 208, height: 80 };
const SIDE = { width: 196, before: 24, after: 16 }; // the gaps between their steps
const LABEL_WIDTH = 112; // "Draft 1"
const GAP = 48; // between the boxes of a row
const ROW = { x: 284, y: 56, gap: 64 };
const LOOP_PADDING = 24;
export const GRAPH_WIDTH = 1792;
/** The loop has room for this many also if fewer are needed. */
const MIN_ROWS = 3;

const nodeX = (i: number) => ROW.x + LABEL_WIDTH + GAP + i * (NODE.width + GAP);
const rowEnd = nodeX(3) + NODE.width;
const rowY = (i: number) => ROW.y + i * (NODE.height + ROW.gap);
const rowMiddle = (i: number) => rowY(i) + NODE.height / 2;

export const graphHeight = (rows: number): number => {
  return rowY(Math.max(rows, MIN_ROWS) - 1) + NODE.height + LOOP_PADDING;
};

/** Top of a step in a column that is centred on the graph. */
const columnY = (i: number, steps: number, gap: number, height: number): number => {
  const column = steps * NODE.height + (steps - 1) * gap;
  return (height - column) / 2 + i * (NODE.height + gap);
};

type Point = readonly [x: number, y: number];

export interface Edge {
  id: string;
  /** The corners of the line, with its ends. */
  points: Point[];
  kind: 'taken' | 'notTaken' | 'back';
}

const wasReached = ({ state }: MadeStep): boolean => state !== 'pending' && state !== 'skipped';

const taken = (is: boolean): Edge['kind'] => (is ? 'taken' : 'notTaken');

const columnEdges = (
  steps: MadeSteps['before'],
  x: number,
  gap: number,
  height: number,
): Edge[] => {
  return steps.slice(1).map((step, i) => {
    const top = columnY(i + 1, steps.length, gap, height);
    return {
      id: step.id,
      points: [
        [x, top - gap],
        [x, top],
      ],
      kind: taken(wasReached(step)),
    };
  });
};

const rowEdges = ({ number, steps }: DraftRow, i: number): Edge[] => {
  const y = rowMiddle(i);
  return steps.map((step, s) => ({
    id: `${step.node}-${number}`,
    points: [
      [nodeX(s) - GAP, y],
      [nodeX(s), y],
    ],
    kind: taken(wasReached(step)),
  }));
};

/** From a failed check to the next draft. */
const backEdges = (rows: DraftRow[]): Edge[] => {
  return rows.slice(0, -1).flatMap((row, i): Edge[] => {
    const back = sentBack(row);
    if (!back) return [];
    const from = nodeX(row.steps.findIndex((s) => s.node === back.node)) + NODE.width / 2;
    const bottom = rowY(i) + NODE.height;
    const middle = bottom + ROW.gap / 2;
    const label = ROW.x + LABEL_WIDTH / 2;
    const points: Point[] = [
      [from, bottom],
      [from, middle],
      [label, middle],
      [label, rowY(i + 1)],
    ];
    return [{ id: `back-${row.number}`, points, kind: 'back' }];
  });
};

/** `rowCount` includes the rows of drafts that were not written. It is 0 at N1. */
export const graphEdges = ({ before, rows, after }: MadeSteps, rowCount: number): Edge[] => {
  const height = graphHeight(rowCount);
  const noDrafts = rowCount === 0;
  const leaves = after[0]?.state !== 'pending';
  const used = rows.findIndex((row) => row.draft?.chosen);
  const lastRow = Math.max(rows.length - 1, 0);

  const start = columnY(before.length - 1, before.length, SIDE.before, height) + NODE.height / 2;
  const enter = rowMiddle(noDrafts ? 1 : 0);
  const exit = rowMiddle(noDrafts ? 1 : used === -1 ? lastRow : used);
  const end = columnY(0, after.length, SIDE.after, height) + NODE.height / 2;
  const right = GRAPH_WIDTH - SIDE.width;

  return [
    ...columnEdges(before, SIDE.width / 2, SIDE.before, height),
    {
      id: 'enter',
      points: [
        [SIDE.width, start],
        [ROW.x - GAP, start],
        [ROW.x - GAP, enter],
        [ROW.x, enter],
      ],
      kind: taken(noDrafts ? leaves : rows.length > 0),
    },
    ...rows.flatMap(rowEdges),
    ...backEdges(rows),
    {
      id: 'exit',
      points: [
        [rowEnd, exit],
        [right - GAP, exit],
        [right - GAP, end],
        [right, end],
      ],
      kind: taken(leaves),
    },
    ...columnEdges(after, right + SIDE.width / 2, SIDE.after, height),
  ];
};
