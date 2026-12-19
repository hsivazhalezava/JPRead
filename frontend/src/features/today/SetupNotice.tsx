import type { AppStatus, SetupItem } from '../../api/types';
import { Button } from '../../components/Button';

const ITEMS: Record<SetupItem, string> = {
  wikinews: 'Wikinews archive',
  scp: 'SCP stories (only for lessons from them)',
  jmdict: 'JMdict dictionary',
  word_list: 'JLPT word list',
};

interface SetupNoticeProps {
  status: AppStatus;
  onCheck: () => void;
}

/** What is still needed before lessons can be made. Nothing if the app is ready. */
export const SetupNotice = ({ status, onCheck }: SetupNoticeProps) => {
  const { setup } = status;
  const { missing } = setup;
  if (missing.length === 0 && status.llm_ready) return null;
  return (
    <section aria-label="Setup">
      <h2>Before the first lesson</h2>
      {missing.length > 0 && (
        <ul>
          {missing.map((item) => (
            <li key={item}>{ITEMS[item]}: missing</li>
          ))}
        </ul>
      )}
      {setup.state === 'running' && (
        <p role="status">
          {setup.message ?? 'Downloading'}... This happens once and can take a few minutes.
        </p>
      )}
      {setup.state === 'failed' && (
        <p role="alert">{setup.message} Restart the app to try the download again.</p>
      )}
      {missing.includes('word_list') && <WordListSteps url={setup.word_list_url} />}
      {!status.llm_ready && (
        <p>
          {status.llm_error} Set it in <code>.env</code> and restart the app.
        </p>
      )}
      <p>Tadoku books do not need any of this.</p>
      <Button onClick={onCheck}>Check again</Button>
    </section>
  );
};

interface WordListStepsProps {
  url: string;
}

const WordListSteps = ({ url }: WordListStepsProps) => {
  return (
    <>
      <p>The JLPT word list has to be added by hand:</p>
      <ol>
        <li>
          Download it from <a href={url}>Kaggle</a> (a free account is needed).
        </li>
        <li>
          Save it as <code>data/jlpt/jlpt_vocab.csv</code> in the app folder.
        </li>
        <li>Press Check again.</li>
      </ol>
    </>
  );
};
