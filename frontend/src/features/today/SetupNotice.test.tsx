import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { AppStatus } from '../../api/types';
import { makeStatus } from '../../test/helpers';
import { SetupNotice } from './SetupNotice';

const show = (changes: Partial<AppStatus>) =>
  render(<SetupNotice status={makeStatus(changes)} sources={['wikinews']} onCheck={vi.fn()} />);

it('shows nothing when the app is ready', () => {
  expect(show({}).container).toBeEmptyDOMElement();
});

it('explains how to add the word list, and shows the download', () => {
  show({
    setup: {
      state: 'running',
      message: 'Downloading jmdict',
      missing: ['jmdict', 'word_list'],
      word_list_url: 'https://kaggle.test/list',
    },
  });
  expect(screen.getByRole('status')).toHaveTextContent('Downloading jmdict');
  expect(screen.getByRole('link', { name: 'Kaggle' })).toHaveAttribute(
    'href',
    'https://kaggle.test/list',
  );
  expect(screen.getByText('data/jlpt/jlpt_vocab.csv')).toBeVisible();
});

it('says which key is missing', () => {
  show({ llm_ready: false, llm_error: 'GEMINI_API_KEY is not set.' });
  expect(screen.getByText(/GEMINI_API_KEY is not set/)).toBeVisible();
});

it('says which download failed, and why', () => {
  const { setup } = makeStatus();
  const message = 'Downloading jmdict failed: no connection';
  show({ setup: { ...setup, state: 'failed', message, missing: ['jmdict', 'scp'] } });
  expect(screen.getByRole('alert')).toHaveTextContent('no connection');
  expect(screen.getByText('✗ Download failed')).toBeVisible();
});
