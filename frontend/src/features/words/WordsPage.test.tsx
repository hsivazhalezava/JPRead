import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import { accept, answer, makeKnownGrammar, makeWord, renderAt, server } from '../../test/helpers';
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
  expect(row).toHaveTextContent('18 Dec 2026');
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

  // Undo saves it again, with a new id.
  const saved = accept('post', '/words', makeWord({ id: 9, word: '駅', reading: 'えき' }), 201);
  expect(screen.getByRole('status')).toHaveTextContent('Removed 駅.');
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveFocus();
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByText('2 saved words')).toBeVisible();
  expect(saved).toEqual([{ lesson_id: 'run1', word: '駅', reading: 'えき' }]);
  expect(screen.getByRole('status')).toBeEmptyDOMElement();
});

it('finds words by their word, reading or meaning', async () => {
  answer('/words', [
    makeWord({ id: 2, word: '駅', reading: 'えき', meaning: 'station' }),
    makeWord(),
  ]);
  renderAt(<WordsPage />);
  const search = await screen.findByRole('searchbox', { name: 'Search' });
  for (const query of ['駅', 'えき', 'Station']) {
    await userEvent.clear(search);
    await userEvent.type(search, query);
    expect(screen.getByRole('rowheader')).toHaveTextContent('駅');
  }
  await userEvent.type(search, 'xyz');
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Clear search' }));
  expect(screen.getAllByRole('rowheader')).toHaveLength(2);
});

it('shows the words in pages, and a search starts at the first', async () => {
  answer(
    '/words',
    Array.from({ length: 24 }, (_, i) => makeWord({ id: i, word: `語${i}` })),
  );
  renderAt(<WordsPage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Page 3' }));
  expect(screen.getAllByRole('rowheader').map((th) => th.textContent)).toEqual(['語22', '語23']);
  await userEvent.type(screen.getByRole('searchbox'), '語');
  expect(screen.getAllByRole('rowheader')[0]).toHaveTextContent('語0');
});

it('says how to save words when there are none', async () => {
  renderAt(<WordsPage />);
  expect(await screen.findByText('No saved words yet')).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();
});

const openGrammar = async () => {
  renderAt(<WordsPage />);
  await userEvent.click(screen.getByRole('tab', { name: 'Known grammar' }));
};

it('lists the known grammar, removes a pattern and brings it back', async () => {
  answer('/known_grammar', [
    makeKnownGrammar({ id: 2, pattern: '〜ため' }),
    makeKnownGrammar({ id: 1 }),
  ]);
  const removed: string[] = [];
  server.use(
    http.delete('*/api/known_grammar/:id', ({ params }) => {
      removed.push(String(params.id));
      return new HttpResponse(null, { status: 204 });
    }),
  );
  await openGrammar();
  expect(await screen.findByRole('row', { name: /〜によると.*18 Dec 2026/ })).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole('button', { name: 'Remove 〜ため' }));
  expect(await screen.findByText(/^1 known pattern\./)).toBeVisible();
  expect(removed).toEqual(['2']);
  expect(screen.getByRole('status')).toHaveTextContent('Removed 〜ため.');
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveFocus();

  const again = makeKnownGrammar({ id: 9, pattern: '〜ため' });
  const added = accept('post', '/known_grammar', again, 201);
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByText(/^2 known patterns\./)).toBeVisible();
  expect(added).toEqual([{ lesson_id: 'run1', pattern: '〜ため' }]);
  expect(screen.getByRole('status')).toBeEmptyDOMElement();
});

it('keeps a pattern that could not be removed, and says why', async () => {
  answer('/known_grammar', [makeKnownGrammar()]);
  server.use(
    http.delete('*/api/known_grammar/:id', () =>
      HttpResponse.json({ detail: 'No known pattern 1.' }, { status: 404 }),
    ),
  );
  await openGrammar();
  await userEvent.click(await screen.findByRole('button', { name: 'Remove 〜によると' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No known pattern 1.');
  expect(screen.getByRole('rowheader')).toHaveTextContent('〜によると');
});

it('shows the known grammar in pages', async () => {
  answer(
    '/known_grammar',
    Array.from({ length: 12 }, (_, i) => makeKnownGrammar({ id: i, pattern: `〜${i}` })),
  );
  await openGrammar();
  await userEvent.click(await screen.findByRole('button', { name: 'Page 2' }));
  expect(screen.getByRole('rowheader')).toHaveTextContent('〜11');
});

it('moves between the lists with the arrow keys', async () => {
  answer('/known_grammar', []);
  await openGrammar();
  await userEvent.keyboard('{ArrowLeft}');
  expect(screen.getByRole('tab', { name: 'Saved words' })).toHaveFocus();
  expect(await screen.findByText('No saved words yet')).toBeVisible();
});

it('says how to mark grammar as known when there is none', async () => {
  answer('/known_grammar', []);
  await openGrammar();
  expect(await screen.findByText('No known grammar yet')).toBeVisible();
});
