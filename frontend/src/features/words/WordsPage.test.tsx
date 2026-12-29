import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it } from 'vitest';
import {
  accept,
  answer,
  makeKnownGrammar,
  makeKnownWord,
  makeWord,
  renderAt,
  server,
} from '../../test/helpers';
import { WordsPage } from './WordsPage';

it('lists the words with their lesson, and removes one', async () => {
  const station = makeWord({
    id: 2,
    word: '駅',
    reading: 'えき',
    meaning: 'station',
    meaning_source: 'jmdict',
  });
  answer('/words', [station, makeWord()]);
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

  const undone = accept('post', '/undo', {});
  expect(screen.getByRole('row', { name: /^Removed 駅\./ })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveFocus();
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveAccessibleDescription('Removed 駅.');
  const undoCell = screen.getByRole('button', { name: 'Undo' }).closest('td');
  expect(undoCell).toBe(screen.getByRole('row', { name: /^Removed 駅/ }).lastElementChild);
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByText('2 saved words')).toBeVisible();
  expect(undone).toEqual([station]);
  expect(screen.queryByText(/^Removed/)).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Remove 駅' })).toHaveFocus();
});

it('keeps removed words in their place, each with its own Undo', async () => {
  const oldest = makeWord({ id: 1, word: '町' });
  answer('/words', [makeWord({ id: 3, word: '駅' }), makeWord({ id: 2 }), oldest]);
  server.use(http.delete('*/api/words/:id', () => new HttpResponse(null, { status: 204 })));
  accept('post', '/undo', {});
  renderAt(<WordsPage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Remove 町' }));
  expect(await screen.findByText('2 saved words')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Remove 駅' }));
  expect(await screen.findByText('1 saved word')).toBeVisible();
  const rows = screen.getAllByRole('row').map((row) => row.textContent);
  expect(rows[1]).toContain('Removed 駅.');
  expect(rows[3]).toContain('Removed 町.');

  const [undoStation] = screen.getAllByRole('button', { name: 'Undo' });
  if (!undoStation) throw new Error('no Undo');
  await userEvent.click(undoStation);
  expect(await screen.findByText('2 saved words')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByText('3 saved words')).toBeVisible();
  const words = screen.getAllByRole('rowheader').map((th) => th.textContent);
  expect(words).toEqual(['駅', '発表', '町']);
});

it('lists words and grammar whose lesson was deleted, without a link', async () => {
  const deleted = { lesson_id: null, lesson_title: null };
  answer('/words', [makeWord(deleted)]);
  answer('/known_grammar', [makeKnownGrammar(deleted)]);
  renderAt(<WordsPage />);
  const word = await screen.findByRole('row', { name: /発表/ });
  expect(within(word).getByRole('cell', { name: '-' })).toBeVisible();
  expect(within(word).queryByRole('link')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('tab', { name: 'Known grammar' }));
  const pattern = await screen.findByRole('row', { name: /〜によると/ });
  expect(within(pattern).getByRole('cell', { name: '-' })).toBeVisible();
  expect(within(pattern).queryByRole('link')).not.toBeInTheDocument();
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
  expect(screen.getByRole('heading', { name: 'Nothing matches "Stationxyz"' })).toBeVisible();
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

it('keeps the last word in the list after removing it, so that it can be brought back', async () => {
  answer('/words', [makeWord()]);
  server.use(http.delete('*/api/words/:id', () => new HttpResponse(null, { status: 204 })));
  renderAt(<WordsPage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Remove 発表' }));
  expect(await screen.findByText('0 saved words')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Undo' })).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();
});

it('keeps the focus while a word is being removed, and ignores more presses', async () => {
  answer('/words', [makeWord()]);
  const removed: string[] = [];
  const response = Promise.withResolvers<undefined>();
  server.use(
    http.delete('*/api/words/:id', async ({ params }) => {
      removed.push(String(params.id));
      await response.promise;
      return new HttpResponse(null, { status: 204 });
    }),
  );
  renderAt(<WordsPage />);
  const button = await screen.findByRole('button', { name: 'Remove 発表' });
  await userEvent.click(button);
  await waitFor(() => expect(removed).toHaveLength(1));
  expect(button).toHaveAttribute('aria-disabled', 'true');
  expect(button).toHaveFocus();
  await userEvent.keyboard('{Enter}');

  response.resolve(undefined);
  expect(await screen.findByRole('button', { name: 'Undo' })).toHaveFocus();
  expect(removed).toHaveLength(1);
});

it('says how to save words when there are none', async () => {
  renderAt(<WordsPage />);
  expect(await screen.findByText('No saved words yet')).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();
});

const openKnownWords = async () => {
  renderAt(<WordsPage />);
  await userEvent.click(screen.getByRole('tab', { name: 'Known words' }));
};

it('lists the known words, finds, removes and brings one back', async () => {
  const medal = makeKnownWord({ id: 2, word: 'メダル', reading: 'メダル', meaning: 'medal' });
  answer('/known_words', [medal, makeKnownWord({ meaning_source: 'jmdict' })]);
  const removed: string[] = [];
  server.use(
    http.delete('*/api/known_words/:id', ({ params }) => {
      removed.push(String(params.id));
      return new HttpResponse(null, { status: 204 });
    }),
  );
  await openKnownWords();
  expect(await screen.findByRole('row', { name: /発表.*announcement.*18 Dec 2026/ })).toBeVisible();
  expect(screen.getByRole('columnheader', { name: 'Marked' })).toBeVisible();
  expect(screen.getByText(/JMdict/)).toBeVisible();
  expect(screen.queryByRole('link', { name: /Export/ })).not.toBeInTheDocument();

  await userEvent.type(screen.getByRole('searchbox', { name: 'Search' }), 'medal');
  expect(screen.getByRole('rowheader')).toHaveTextContent('メダル');
  screen.getByRole('button', { name: 'Remove メダル' }).focus();
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByText(/^1 known word\./)).toBeVisible();
  expect(removed).toEqual(['2']);

  const undone = accept('post', '/undo', {});
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveFocus();
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByText(/^2 known words\./)).toBeVisible();
  expect(undone).toEqual([medal]);
});

it('says how to mark words as known when there are none', async () => {
  await openKnownWords();
  expect(await screen.findByText('No known words yet')).toBeVisible();
});

const openGrammar = async () => {
  renderAt(<WordsPage />);
  await userEvent.click(screen.getByRole('tab', { name: 'Known grammar' }));
};

it('lists the known grammar, removes a pattern and brings it back', async () => {
  const pattern = makeKnownGrammar({ id: 2, pattern: '〜ため' });
  answer('/known_grammar', [pattern, makeKnownGrammar({ id: 1 })]);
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
  expect(screen.getByRole('row', { name: /^Removed 〜ため\./ })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Undo' })).toHaveFocus();

  const undone = accept('post', '/undo', {});
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByText(/^2 known patterns\./)).toBeVisible();
  expect(undone).toEqual([pattern]);
  expect(screen.getByRole('button', { name: 'Remove 〜ため' })).toBeVisible();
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
  expect(screen.getByRole('tab', { name: 'Known words' })).toHaveFocus();
  expect(await screen.findByText('No known words yet')).toBeVisible();
});

it('says how to mark grammar as known when there is none', async () => {
  answer('/known_grammar', []);
  await openGrammar();
  expect(await screen.findByText('No known grammar yet')).toBeVisible();
});
