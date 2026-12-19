import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { answer, makeWord, renderAt, server } from '../../test/helpers';
import { WordsPage } from './WordsPage';

it('lists the words with their lesson, and removes one', async () => {
  answer('/words', [
    makeWord({ id: 2, word: '駅', reading: 'えき', meaning: 'station', meaning_source: 'jmdict' }),
    makeWord(),
  ]);
  const removed: string[] = [];
  server.use(
    http.delete('*/api/words/:id', ({ params }) => {
      removed.push(String(params.id));
      return new HttpResponse(null, { status: 204 });
    }),
  );
  renderAt(<WordsPage />);

  const row = await screen.findByRole('row', { name: /発表.*announcement/ });
  expect(row).toHaveTextContent('18 December 2026');
  expect(screen.getAllByRole('link', { name: '新しい電車' })[0]).toHaveAttribute(
    'href',
    '/lessons/run1',
  );
  expect(screen.getByRole('link', { name: /Export CSV/ })).toHaveAttribute(
    'href',
    '/api/words/export.csv',
  );
  expect(screen.getByText(/JMdict/)).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: 'Remove 駅' }));
  expect(await screen.findByText('1 saved word')).toBeVisible();
  expect(removed).toEqual(['2']);
  expect(screen.queryByText(/JMdict/)).not.toBeInTheDocument();
});

it('says how to save words when there are none', async () => {
  renderAt(<WordsPage />);
  expect(await screen.findByText(/No words yet/)).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();
});
