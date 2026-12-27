import { useState } from 'react';
import { useNavigate } from 'react-router';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  type RunStarted,
  type UnfinishedLesson,
  type UnfinishedRun,
} from '../../api/types';
import { Button } from '../../components/Button';
import { Chip, type ChipTone } from '../../components/Chip';
import { ErrorText } from '../../components/ErrorText';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { useAction } from '../../hooks/useAction';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDateTime, formatShortDate, resumeLabel, runSourceLabel } from '../../utils/format';
import { AppRoute, makingRoute } from '../../utils/routes';
import { stoppedLevelOf } from './filters';
import { LevelCell, TitleCell } from './LibraryCells';
import styles from './LibraryPage.module.css';

const STATUS_NAMES: Record<UnfinishedRun['status'], string> = {
  [RunStatus.PAUSED_QUOTA]: 'Paused',
  [RunStatus.PAUSED_SPENDING]: 'Paused',
  [RunStatus.INTERRUPTED]: 'Interrupted',
  [RunStatus.FAILED]: 'Failed',
};

const STATUS_TONES: Record<UnfinishedRun['status'], ChipTone> = {
  [RunStatus.PAUSED_QUOTA]: 'warn',
  [RunStatus.PAUSED_SPENDING]: 'warn',
  [RunStatus.INTERRUPTED]: 'warn',
  [RunStatus.FAILED]: 'bad',
};
const PAGE = 5;

interface StoppedLessonsProps {
  lessons: UnfinishedLesson[];
}

/** Give it the filters as key, so that other lessons start at the first page. */
export const StoppedLessons = ({ lessons }: StoppedLessonsProps) => {
  const { busy, error, run: act } = useAction();
  const navigate = useNavigate();
  const [wanted, setPage] = useState(0);
  const { rows, page } = pageOf(lessons, wanted, PAGE);

  const resume = (id: string) =>
    void act(async () => {
      await post<RunStarted>(apiPaths.runs, { resume_run_id: id });
      await navigate(AppRoute.TODAY); // Today shows the progress
    });

  return (
    <>
      <ErrorText error={error} />
      <Table fixed compact>
        <thead>
          <tr>
            <th scope="col" className={styles.narrowColumn}>
              Date
            </th>
            <th scope="col">Title</th>
            <th scope="col" className={styles.reasonColumn}>
              What happened
            </th>
            <th scope="col" className={styles.sourceColumn}>
              Source
            </th>
            <th scope="col" className={styles.levelColumn}>
              Level
            </th>
            <th scope="col" className={styles.narrowColumn}>
              Status
            </th>
            <th scope="col" aria-label="Actions" className={styles.narrowColumn} />
          </tr>
        </thead>
        <tbody>
          {rows.map((lesson) => (
            <StoppedRow key={lesson.run.id} lesson={lesson} disabled={busy} onResume={resume} />
          ))}
        </tbody>
      </Table>
      <Pager
        label="Pages of stopped lessons"
        noun="lessons"
        total={lessons.length}
        size={PAGE}
        page={page}
        onPageChange={setPage}
      />
    </>
  );
};

interface StoppedRowProps {
  lesson: UnfinishedLesson;
  disabled: boolean;
  onResume: (id: string) => void;
}

const StoppedRow = ({ lesson, disabled, onResume }: StoppedRowProps) => {
  const { run, title, can_continue: canContinue } = lesson;
  const quotaBack = useHasPassed(run.resets_at);
  return (
    <tr>
      <td className={styles.date}>{formatShortDate(run.lesson_date)}</td>
      {/* How it was made shows how far it got. */}
      <TitleCell title={title} to={makingRoute(run.id)} />
      <td>
        <span className={styles.reason}>
          <Reason lesson={lesson} quotaBack={quotaBack} />
        </span>
      </td>
      <td>{runSourceLabel(run.source)}</td>
      <LevelCell level={stoppedLevelOf(lesson)} />
      <td>
        <Chip outlined tone={STATUS_TONES[run.status]}>
          {STATUS_NAMES[run.status]}
        </Chip>
      </td>
      <td className={styles.action}>
        {canContinue && (
          <Button
            small
            disabled={disabled || !(quotaBack || run.status === RunStatus.PAUSED_SPENDING)}
            onClick={() => onResume(run.id)}
          >
            {resumeLabel(run.status)}
          </Button>
        )}
      </td>
    </tr>
  );
};

interface ReasonProps {
  lesson: UnfinishedLesson;
  quotaBack: boolean;
}

const Reason = ({ lesson, quotaBack }: ReasonProps) => {
  const { run, can_continue: canContinue } = lesson;
  if (run.status === RunStatus.FAILED) return run.error;
  if (!canContinue) return 'It was started with other AI models, so it cannot continue now.';
  if (run.status === RunStatus.PAUSED_SPENDING) {
    return quotaBack
      ? 'The monthly spending limit was reached. A new month has started since.'
      : 'The monthly spending limit was reached. Raise it in Settings to go on now.';
  }
  if (run.status !== RunStatus.PAUSED_QUOTA) return 'The app stopped while making it.';
  if (quotaBack) return 'The daily AI limit was reached. It has reset since.';
  return (
    <>
      The daily AI limit was reached. It resets at{' '}
      <time dateTime={run.resets_at}>{formatDateTime(run.resets_at)}</time>.
    </>
  );
};
