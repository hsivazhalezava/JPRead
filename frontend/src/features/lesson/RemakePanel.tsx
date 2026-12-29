import { useState } from 'react';
import { post } from '../../api/client';
import { apiPaths } from '../../api/paths';
import type {
  Level,
  Profile,
  RemakeOptions,
  RunRequest,
  RunStarted,
  TextLesson,
} from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { LoadState } from '../../components/LoadState';
import { Notice } from '../../components/Notice';
import { RadioGroup } from '../../components/RadioGroup';
import { SidePanel } from '../../components/SidePanel';
import { useAction } from '../../hooks/useAction';
import { useGet } from '../../hooks/useGet';
import { RemakeModels } from './RemakeModels';
import styles from './RemakePanel.module.css';

const PROFILE_NAMES: Record<Profile, string> = { lite: 'Lite', main: 'Main' };
const PROFILES = [
  { value: 'lite', label: PROFILE_NAMES.lite },
  { value: 'main', label: PROFILE_NAMES.main },
] as const;

const COST: Record<Profile, string> = {
  lite: "It starts from the beginning and uses AI requests from today's limit.",
  main: 'It starts from the beginning and costs money, which counts towards the monthly limit in Settings.',
};

interface RemakeProps {
  lesson: TextLesson;
  onClose: () => void;
  /** Gets the id of the new run. */
  onStarted: (runId: string) => Promise<void>;
}

interface RemakePanelProps extends RemakeProps {
  open: boolean;
}

/** Makes a lesson again from the same text, at a chosen level and with the models used now. */
export const RemakePanel = ({ lesson, open, onClose, onStarted }: RemakePanelProps) => {
  return (
    <SidePanel
      title="Remake lesson"
      note={<span lang="ja">{lesson.title}</span>}
      open={open}
      onClose={onClose}
    >
      {/* Mounted again each time, because the limits and the configuration change. */}
      {open && <Remake lesson={lesson} onClose={onClose} onStarted={onStarted} />}
    </SidePanel>
  );
};

const Remake = (props: RemakeProps) => {
  const { data, error, reload } = useGet<RemakeOptions>(apiPaths.lessonRemake(props.lesson.id));
  if (!data) {
    return (
      <div>
        <LoadState error={error} onRetry={reload} />
      </div>
    );
  }
  return <RemakeForm options={data} {...props} />;
};

interface RemakeFormProps extends RemakeProps {
  options: RemakeOptions;
}

const RemakeForm = ({ options, lesson, onClose, onStarted }: RemakeFormProps) => {
  const [level, setLevel] = useState<Level>(options.level);
  const [profile, setProfile] = useState<Profile>(options.profile);
  const { busy, error, run } = useAction();
  const chosen = options.profiles.find((p) => p.profile === profile);

  const start = () =>
    void run(async () => {
      const request: RunRequest = { remake_lesson_id: lesson.id, level, profile };
      const { id } = await post<RunStarted>(apiPaths.runs, request);
      await onStarted(id);
    });

  return (
    <div className={styles.form}>
      <p>
        The same text, made again from the beginning: simplified, checked, translated, with new
        furigana and audio.
      </p>
      <RadioGroup
        legend="Level"
        hint={`This lesson was made for ${options.level}. At N1 the original text is used as it is.`}
        options={options.levels.map((value) => ({ value, label: value }))}
        value={level}
        disabled={busy}
        onChange={setLevel}
      />
      <RadioGroup
        legend="Profile"
        hint={`This lesson was made with ${PROFILE_NAMES[options.made_with_profile]}. Your choice is only for this remake.`}
        options={PROFILES}
        value={profile}
        disabled={busy}
        onChange={setProfile}
      >
        {chosen?.error && (
          <Notice tone="warn" role="status">
            {PROFILE_NAMES[profile]} cannot be used: {chosen.error}
          </Notice>
        )}
      </RadioGroup>
      <section>
        <h3>Models</h3>
        <p className={styles.hint}>They are set in the configuration file, not here.</p>
        <RemakeModels
          source={lesson.source}
          level={level}
          models={chosen?.models ?? {}}
          madeAt={options.level}
          madeWith={options.made_with}
        />
      </section>
      <section>
        <h3>Good to know</h3>
        <ul>
          <li>{COST[profile]}</li>
          <li>Progress is shown on Today. If the remake fails, this lesson stays as it is.</li>
          <li>
            The remake is saved as a new lesson. This lesson moves to Outdated lessons in the
            Library and stays there until you delete it.
          </li>
          <li>Your translations, coach feedback and rating stay with this lesson.</li>
        </ul>
      </section>
      <ErrorText error={error} />
      <div className={styles.footer}>
        <Button variant="link" onClick={onClose}>
          Cancel
        </Button>
        <Button
          variant="primary"
          busy={busy}
          disabled={!chosen || chosen.error !== null}
          onClick={start}
        >
          Remake at {level}
        </Button>
      </div>
    </div>
  );
};
