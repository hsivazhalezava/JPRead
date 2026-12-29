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
import { DateTime } from '../../components/DateTime';
import { ErrorText } from '../../components/ErrorText';
import { PagedTable } from '../../components/PagedTable';
import { useAction } from '../../hooks/useAction';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatShortDate, resumeLabel, runSourceLabel } from '../../utils/format';
import { AppRoute, makingRoute } from '../../utils/routes';
import { mustWaitForReset } from '../../utils/runs';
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
const COLUMNS = [
  { columnName: 'Date', className: styles.narrowColumn },
  { columnName: 'Title' },
  { columnName: 'What happened', className: styles.reasonColumn },
  { columnName: 'Source', className: styles.sourceColumn },
  { columnName: 'Level', className: styles.levelColumn },
  { columnName: 'Status', className: styles.narrowColumn },
  { ariaColumnName: 'Actions', className: styles.narrowColumn },
];

interface StoppedLessonsProps {
  lessons: UnfinishedLesson[];
}

/** Pass the filters as `key`, to go back to page 1 when they change. */
export const StoppedLessons = ({ lessons }: StoppedLessonsProps) => {
  const { busy, error, run: act } = useAction();
  const navigate = useNavigate();

  const resume = (id: string) =>
    void act(async () => {
      await post<RunStarted>(apiPaths.runs, { resume_run_id: id });
      await navigate(AppRoute.TODAY); // Today shows the progress
    });

  return (
    <>
      <ErrorText error={error} />
      <PagedTable
        columns={COLUMNS}
        items={lessons}
        pageSize={PAGE}
        pagerLabel="Pages of stopped lessons"
        noun="lessons"
        compact
      >
        {(lesson) => (
          <StoppedRow key={lesson.run.id} lesson={lesson} disabled={busy} onResume={resume} />
        )}
      </PagedTable>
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
  const hasLimitReset = useHasPassed(run.resets_at);
  return (
    <tr>
      <td className={styles.date}>{formatShortDate(run.lesson_date)}</td>
      {/* There is no lesson to open, so the title links to How it was made. */}
      <TitleCell title={title} to={makingRoute(run.id)}>
        {run.is_remake && <Chip>Remake</Chip>}
      </TitleCell>
      <td>
        <span className={styles.reason}>
          <Reason lesson={lesson} hasLimitReset={hasLimitReset} />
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
            size="small"
            disabled={disabled || mustWaitForReset(run.status, hasLimitReset)}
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
  hasLimitReset: boolean;
}

const Reason = ({ lesson, hasLimitReset }: ReasonProps) => {
  const { run, can_continue: canContinue } = lesson;
  if (run.status === RunStatus.FAILED) return run.error;
  if (!canContinue) return 'It was started with other AI models, so it cannot continue now.';
  if (run.status === RunStatus.PAUSED_SPENDING) {
    return hasLimitReset
      ? 'The monthly spending limit was reached. A new month has started since.'
      : 'The monthly spending limit was reached. Raise it in Settings to go on now.';
  }
  if (run.status !== RunStatus.PAUSED_QUOTA) return 'The app stopped while making it.';
  if (hasLimitReset) return 'The daily AI limit was reached. It has reset since.';
  return (
    <>
      The daily AI limit was reached. It resets at <DateTime iso={run.resets_at} />.
    </>
  );
};
