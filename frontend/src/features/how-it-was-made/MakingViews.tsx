import { useId, useState, type ReactNode } from 'react';
import type { Making } from '../../api/types';
import { TabList } from '../../components/TabList';
import { Comparison } from './Comparison';
import { DraftPanel } from './DraftPanel';
import { draftStatus } from './drafts';
import { madeSteps, type MadeSteps } from './making';
import styles from './MakingViews.module.css';
import { Pipeline } from './Pipeline';
import { Requests } from './Requests';

interface View {
  id: string;
  label: ReactNode;
  content: ReactNode;
}

const PIPELINE = 'pipeline';
const draftView = (number: number) => `draft-${number}`;

const draftViews = (making: Making, { rows }: MadeSteps): View[] => {
  return rows.flatMap((row) => {
    if (!row.draft) return [];
    const { tab, tone } = draftStatus(row);
    return [
      {
        id: draftView(row.number),
        label: (
          <>
            Draft {row.number} <span className={styles[tone]}>{tab}</span>
          </>
        ),
        content: <DraftPanel row={row} draft={row.draft} making={making} />,
      },
    ];
  });
};

/** What else is stored. A book has none of it, and a run that stopped early not all. */
const otherViews = (making: Making): View[] => {
  const { run, source_text: original, llm_calls: calls } = making;
  const views: View[] = [];
  if (original !== null) {
    views.push({
      id: 'texts',
      label: run.target_level === 'N1' ? 'Original text' : 'Original and final',
      content: <Comparison making={making} original={original} />,
    });
  }
  if (calls.length > 0) {
    views.push({
      id: 'requests',
      label: 'Requests and tokens',
      content: <Requests making={making} />,
    });
  }
  return views;
};

interface MakingViewsProps {
  making: Making;
}

export const MakingViews = ({ making }: MakingViewsProps) => {
  const [wanted, setWanted] = useState(PIPELINE);
  const [selected, setSelected] = useState<string | null>(null); // kept while another tab is open
  const id = useId();
  const made = madeSteps(making);

  const openDraft = (number: number) => {
    const view = draftView(number);
    setWanted(view);
    // The button that was pressed goes away, and the focus with it.
    document.getElementById(`${id}-${view}`)?.focus();
  };

  const pipeline: View = {
    id: PIPELINE,
    label: 'Pipeline',
    content: (
      <Pipeline
        making={making}
        made={made}
        selected={selected}
        onSelect={setSelected}
        onOpenDraft={openDraft}
      />
    ),
  };
  const views = [pipeline, ...draftViews(making, made), ...otherViews(making)];
  const open = views.find((view) => view.id === wanted) ?? pipeline;

  return (
    <>
      <div className={styles.tabs}>
        <TabList
          id={id}
          label="Views"
          tabs={views.map((view) => ({ value: view.id, label: view.label }))}
          open={open.id}
          onOpen={setWanted}
        />
      </div>
      {/* The key starts each view at its top. With tabIndex, the keyboard can scroll it. */}
      <div
        key={open.id}
        role="tabpanel"
        id={`${id}-panel`}
        aria-labelledby={`${id}-${open.id}`}
        tabIndex={0}
        className={styles.panel}
      >
        {open.content}
      </div>
    </>
  );
};
