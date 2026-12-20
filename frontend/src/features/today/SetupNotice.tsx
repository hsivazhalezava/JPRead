import type { ReactNode } from 'react';
import type { AppStatus, SetupItem } from '../../api/types';
import { Button } from '../../components/Button';
import { Card } from '../../components/Card';
import { Chip, type ChipTone } from '../../components/Chip';
import { canMake, itemState, neededItems, type ItemState } from './setup';
import styles from './SetupNotice.module.css';

const ITEMS: Record<SetupItem, string> = {
  wikinews: 'Wikinews archive',
  scp: 'SCP stories',
  jmdict: 'Dictionary (JMdict)',
  word_list: 'JLPT word list',
};

const STATES: Record<ItemState, { name: string; tone: ChipTone }> = {
  ready: { name: '✓ Ready', tone: 'ok' },
  downloading: { name: '… Downloading', tone: 'neutral' },
  waiting: { name: 'Waiting', tone: 'neutral' },
  failed: { name: '✗ Download failed', tone: 'bad' },
  missing: { name: '✗ Missing', tone: 'bad' },
};

interface SetupNoticeProps {
  status: AppStatus;
  /** The sources a lesson could be made from here. */
  sources: string[];
  onCheck: () => void;
}

/** What these sources need, and what is missing of it. Nothing if nothing is. */
export const SetupNotice = ({ status, sources, onCheck }: SetupNoticeProps) => {
  if (sources.every((source) => canMake(status, source))) return null;
  const { setup, llm_ready: llmReady, llm_error: llmError } = status;
  return (
    <Card aria-label="Setup">
      <h2>Getting ready</h2>
      <p>The lesson can be made once everything below is ready.</p>
      <ul className={styles.items}>
        {neededItems(sources).map((item) => {
          const state = itemState(setup, item);
          return (
            <Item key={item} name={ITEMS[item]} state={state}>
              <ItemHelp item={item} state={state} setup={setup} />
            </Item>
          );
        })}
        <Item name="AI key" state={llmReady ? 'ready' : 'missing'}>
          {!llmReady && (
            <p>
              {llmError} Set it in <code>.env</code> and restart the app.
            </p>
          )}
        </Item>
      </ul>
      <p>Tadoku books do not need any of this.</p>
      <Button onClick={onCheck}>Check again</Button>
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

interface ItemHelpProps {
  item: SetupItem;
  state: ItemState;
  setup: AppStatus['setup'];
}

const ItemHelp = ({ item, state, setup }: ItemHelpProps) => {
  switch (state) {
    case 'ready':
      return null;
    case 'waiting':
      return <p>It is downloaded after the one before it.</p>;
    case 'downloading':
      return (
        <p role="status">
          {setup.message ?? 'Downloading'}... This happens once and can take a few minutes.
        </p>
      );
    case 'failed':
      return (
        <div role="alert">
          <p className={styles.error}>{setup.message}</p>
          <p>Check the internet connection, then restart the app to try again.</p>
        </div>
      );
    case 'missing':
      return item === 'word_list' ? (
        <WordListSteps url={setup.word_list_url} />
      ) : (
        <p>The app downloads it when it starts.</p>
      );
  }
};

interface WordListStepsProps {
  url: string;
}

const WordListSteps = ({ url }: WordListStepsProps) => {
  return (
    <>
      <p>Level checks need it, and it has to be added by hand:</p>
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
