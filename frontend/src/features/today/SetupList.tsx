import type { ReactNode } from 'react';
import type { AppStatus, SetupItem } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Chip, type ChipTone } from '../../components/Chip';
import { itemState, type ItemState } from './setup';
import styles from './SetupList.module.css';

const STATES: Record<ItemState, { name: string; tone: ChipTone }> = {
  ready: { name: '✓ Ready', tone: 'ok' },
  downloading: { name: '… Downloading', tone: 'neutral' },
  waiting: { name: 'Waiting', tone: 'quiet' },
  failed: { name: '✗ Download failed', tone: 'bad' },
  missing: { name: '✗ Missing', tone: 'bad' },
};

interface ItemTexts {
  name: string;
  downloading: string;
  ready: string;
}

const KEPT = 'Downloaded and kept on this computer.';
const DOWNLOADS: Record<Exclude<SetupItem, 'word_list'>, ItemTexts> = {
  jmdict: {
    name: 'Dictionary (JMdict)',
    downloading: 'Downloaded once and kept on this computer. You can leave this page open.',
    ready: KEPT,
  },
  wikinews: {
    name: 'Wikinews archive',
    downloading:
      'The Wikinews articles that lessons are picked from, downloaded once and kept on this computer.',
    ready: KEPT,
  },
  scp: {
    name: 'SCP stories',
    downloading: 'Stories from SCP Foundation Japan, downloaded once and kept on this computer.',
    ready: KEPT,
  },
};

interface SetupListProps {
  status: AppStatus;
  onCheck: () => void;
}

/** Everything the app needs, and what is missing of it. */
export const SetupList = ({ status, onCheck }: SetupListProps) => {
  const { setup, llm_ready: llmReady, llm_error: llmError } = status;
  const download = (item: keyof typeof DOWNLOADS) => {
    const { name, ...texts } = DOWNLOADS[item];
    const state = itemState(setup, item);
    return (
      <Item name={name} state={state}>
        <DownloadHelp state={state} texts={texts} error={setup.message} />
      </Item>
    );
  };
  const wordList = itemState(setup, 'word_list');
  return (
    <Card aria-label="Setup" className={styles.card}>
      <ul className={styles.items}>
        {download('jmdict')}
        <Item name="JLPT word list" state={wordList}>
          {wordList === 'ready' ? (
            <p>Found in the data folder.</p>
          ) : (
            <WordListHelp onCheck={onCheck} />
          )}
        </Item>
        <Item name="AI key" state={llmReady ? 'ready' : 'missing'}>
          {llmReady ? <p>Found.</p> : <KeyHelp error={llmError} />}
        </Item>
        {download('wikinews')}
        {download('scp')}
      </ul>
    </Card>
  );
};

interface ItemProps {
  name: string;
  state: ItemState;
  children: ReactNode;
}

const Item = ({ name, state, children }: ItemProps) => {
  return (
    <li>
      <div className={styles.name}>
        <strong>{name}</strong>
        <Chip tone={STATES[state].tone}>{STATES[state].name}</Chip>
      </div>
      <div className={styles.help}>{children}</div>
    </li>
  );
};

interface DownloadHelpProps {
  state: ItemState;
  texts: Pick<ItemTexts, 'downloading' | 'ready'>;
  error: string | null;
}

const DownloadHelp = ({ state, texts, error }: DownloadHelpProps) => {
  switch (state) {
    case 'ready':
      return <p>{texts.ready}</p>;
    case 'downloading':
      return <p role="status">{texts.downloading}</p>;
    case 'waiting':
      return <p>It is downloaded after the one before it.</p>;
    case 'failed':
      return (
        <div role="alert">
          <p>
            The download stopped. Check the internet connection, then restart the app to try again.
          </p>
          {error && <p className={styles.error}>{error}</p>}
        </div>
      );
    case 'missing':
      return <p>The app downloads it when it starts.</p>;
  }
};

interface WordListHelpProps {
  onCheck: () => void;
}

const WordListHelp = ({ onCheck }: WordListHelpProps) => {
  return (
    <>
      <p>Level checks need it, and it can&apos;t be downloaded for you.</p>
      <ol>
        <li>
          Save it as <code>data/jlpt/jlpt_vocab.csv</code> in the app folder. The README there
          describes the format.
        </li>
        <li>Press Check again.</li>
      </ol>
      <Button onClick={onCheck}>Check again</Button>
    </>
  );
};

interface KeyHelpProps {
  error: string | null;
}

const KeyHelp = ({ error }: KeyHelpProps) => {
  return (
    <>
      <p>Lessons are made with an AI model, which needs your own API key.</p>
      {error && <p className={styles.error}>{error}</p>}
      <ol>
        <li>
          Set the key in <code>.env</code> in the app folder.
        </li>
        <li>Restart the app.</li>
      </ol>
    </>
  );
};
