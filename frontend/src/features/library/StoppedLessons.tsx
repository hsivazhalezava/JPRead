import { useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import {
  RunStatus,
  Source,
  type RunStarted,
  type UnfinishedLesson,
  type UnfinishedRun,
} from '../../api/types';
import { Button } from '../../components/Button';
import { Chip, type ChipTone } from '../../components/Chip';
import { Disclosure } from '../../components/Disclosure';
import { ErrorText } from '../../components/ErrorText';
import { Pager } from '../../components/Pager';
import { pageOf } from '../../components/pages';
import { Table } from '../../components/Table';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { useHasPassed } from '../../hooks/useHasPassed';
import { formatDateTime, formatShortDate, resumeLabel, runSourceLabel } from '../../utils/format';
import { AppRoute, makingRoute } from '../../utils/routes';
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
  [RunStatus.INTERRUPTED]: 'neutral',
  [RunStatus.FAILED]: 'bad',
};
const PAGE = 5;

/** Runs of any day that stopped without a lesson. Nothing if there are none. */
export const StoppedLessons = () => {
  const { data, error } = useGet<UnfinishedLesson[]>(apiPaths.unfinishedRuns);
  const { busy, error: startError, run: act } = useAction();
  const navigate = useNavigate();
  const [wanted, setPage] = useState(0);
  if (error) return <ErrorText error={`Lessons that stopped: ${error}`} />;
  if (!data || data.length === 0) return null;

  const resume = (id: string) =>
    void act(async () => {
      await post<RunStarted>(apiPaths.runs, { resume_run_id: id });
      await navigate(AppRoute.TODAY); // Today shows the progress
    });

  const { rows, page } = pageOf(data, wanted, PAGE);
  return (
    <Disclosure
      className={styles.section}
      summary={
        <h2>
          Stopped while being made <span className={styles.count}>{data.length}</span>
        </h2>
      }
    >
      <p>A resumed lesson becomes the lesson of today. Failed ones are listed for two days.</p>
      <ErrorText error={startError} />
      <Table fixed>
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
            <th scope="col" className={styles.narrowColumn}>
              Level
            </th>
            <th scope="col" className={styles.narrowColumn}>
              Status
            </th>
            <th scope="col" className={styles.actionColumn}>
              Continue
            </th>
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
        total={data.length}
        size={PAGE}
        page={page}
        onPageChange={setPage}
      />
    </Disclosure>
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
      <td>{title ? <span lang="ja">{title}</span> : 'No article picked yet'}</td>
      <td>
        <span className={styles.reason}>
          <Reason lesson={lesson} quotaBack={quotaBack} />
        </span>
      </td>
      <td>{runSourceLabel(run.source)}</td>
      <td>{run.source === Source.TADOKU ? '-' : run.target_level}</td>
      <td>
        <Chip tone={STATUS_TONES[run.status]}>{STATUS_NAMES[run.status]}</Chip>
      </td>
      <td>
        <div className={styles.rowActions}>
          {canContinue && (
            <Button
              disabled={disabled || !(quotaBack || run.status === RunStatus.PAUSED_SPENDING)}
              onClick={() => onResume(run.id)}
            >
              {resumeLabel(run.status)}
            </Button>
          )}
          <Link to={makingRoute(run.id)}>See how far it got</Link>
        </div>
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
