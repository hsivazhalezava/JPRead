import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { AppStatus } from '../../api/types';
import { makeStatus } from '../../test/helpers';
import { SetupList } from './SetupList';

const show = (changes: Partial<AppStatus>) =>
  render(<SetupList status={makeStatus(changes)} onCheck={vi.fn()} />);

it('lists everything the app needs', () => {
  show({});
  expect(screen.getAllByText('✓ Ready')).toHaveLength(5);
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('explains how to add the word list, and shows the download', () => {
  show({
    setup: {
      state: 'running',
      message: 'Downloading jmdict',
      missing: ['jmdict', 'word_list'],
    },
  });
  expect(screen.getByText('… Downloading')).toBeVisible();
  expect(screen.getByRole('status')).toHaveTextContent('Downloaded once');
  expect(screen.getByRole('button', { name: 'Check again' })).toBeVisible();
  expect(screen.getByText('data/jlpt/jlpt_vocab.csv')).toBeVisible();
});

it('says which key is missing', () => {
  show({ llm_ready: false, llm_error: 'API_KEY_FREE is not set.' });
  expect(screen.getByText(/API_KEY_FREE is not set/)).toBeVisible();
});

it('says which download failed, and why', () => {
  const { setup } = makeStatus();
  const message = 'Downloading jmdict failed: no connection';
  show({ setup: { ...setup, state: 'failed', message, missing: ['jmdict', 'scp'] } });
  expect(screen.getByRole('alert')).toHaveTextContent('no connection');
  expect(screen.getByText('✗ Download failed')).toBeVisible();
});
