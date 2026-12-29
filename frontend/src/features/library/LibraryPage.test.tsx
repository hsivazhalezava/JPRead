import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, expect, it } from 'vitest';
import { answer, makeRun, makeSummary, renderAt, server, stopped } from '../../test/helpers';
import { LibraryPage } from './LibraryPage';

beforeEach(() => answer('/runs/unfinished', []));

it('lists lessons, and finds them by level and title', async () => {
  answer('/lessons', [
    makeSummary({ audio: 'none' }),
    makeSummary({ id: 'run2', title: '駅', estimated_level: 'N2' }),
  ]);
  renderAt(<LibraryPage />);
  const link = await screen.findByRole('link', { name: '新しい電車' });
  expect(link).toHaveAttribute('href', '/lessons/run1');
  expect(screen.getByText('2 lessons')).toBeVisible();
  const row = screen.getByRole('row', { name: /新しい電車/ });
  expect(row).toHaveTextContent('No audio');
  expect(row).toHaveTextContent('12 Mar 2011');

  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Level' }), 'about N2');
  expect(screen.getByText('1 of 2 lessons')).toBeVisible();
  expect(screen.queryByRole('link', { name: '新しい電車' })).not.toBeInTheDocument();
  await userEvent.type(screen.getByRole('searchbox', { name: 'Search titles' }), '電車');
  expect(screen.getByRole('heading', { name: 'No lessons match' })).toBeVisible();
  expect(screen.getByText('"電車"')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Clear search and filters' }));
  expect(screen.getByRole('link', { name: '新しい電車' })).toBeVisible();
});

it('keeps done lessons apart from unfinished ones, each in pages', async () => {
  const make = (status: 'done' | 'started', n: number) =>
    Array.from({ length: n }, (_, i) =>
      makeSummary({ id: `${status}${i}`, title: `${status} ${i}`, status }),
    );
  answer('/lessons', [...make('done', 10), ...make('started', 6)]);
  renderAt(<LibraryPage />);
  const pages = await screen.findByRole('navigation', { name: 'Pages of done lessons' });
  expect(screen.queryByRole('link', { name: 'done 9' })).not.toBeInTheDocument();
  await userEvent.click(within(pages).getByRole('button', { name: 'Next' }));
  expect(screen.getByRole('link', { name: 'done 9' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'started 0' })).toBeVisible();
  expect(screen.queryByRole('link', { name: 'started 5' })).not.toBeInTheDocument();
  const unfinished = screen.getByRole('navigation', { name: 'Pages of unfinished lessons' });
  await userEvent.click(within(unfinished).getByRole('button', { name: 'Next' }));
  expect(screen.getByRole('link', { name: 'started 5' })).toBeVisible();

  // Both tables are on page 2. A changed filter starts them over.
  await userEvent.type(screen.getByRole('searchbox'), ' ');
  expect(screen.getByRole('link', { name: 'done 0' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'started 0' })).toBeVisible();
  await userEvent.click(screen.getByRole('heading', { name: 'Unfinished 6' }));
  expect(screen.getByText('started 0')).not.toBeVisible();
});

it('says what to do when there are no lessons', async () => {
  server.use(http.get('*/api/lessons', () => HttpResponse.json([])));
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('heading', { name: 'No lessons yet' })).toBeVisible();
});

it('shows which lessons are new, started and done', async () => {
  answer('/lessons', [
    makeSummary({ id: 'a', title: '電車', status: 'new' }),
    makeSummary({ id: 'b', title: '駅', status: 'started' }),
    makeSummary({ id: 'c', title: '町', status: 'done' }),
  ]);
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('row', { name: /電車.*New/ })).toBeVisible();
  expect(screen.getByRole('row', { name: /駅.*Started/ })).toBeVisible();
  expect(screen.getByRole('row', { name: /町.*Done/ })).toBeVisible();
});

it('tells incomplete audio from complete audio', async () => {
  answer('/lessons', [
    makeSummary({ id: 'a', title: '電車', audio: 'some' }),
    makeSummary({ id: 'b', title: '駅', audio: 'all' }),
  ]);
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('row', { name: /電車.*Audio incomplete/ })).toBeVisible();
  expect(screen.getByRole('row', { name: /駅/ })).not.toHaveTextContent(/audio/i);
});

it.each([
  { level: 0, shown: 'Tadoku Level 0' },
  { level: 3, shown: 'about N3' },
])('shows a book of level $level as $shown', async ({ level, shown }) => {
  answer('/lessons', [
    makeSummary({ source: 'tadoku', target_level: null, estimated_level: null, book_level: level }),
  ]);
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('cell', { name: shown })).toBeVisible();
});

it('counts and filters stopped lessons with the others', async () => {
  answer('/lessons', [makeSummary()]);
  answer('/runs/unfinished', [
    { run: makeRun(stopped('interrupted')), title: '眠い町', can_continue: true },
  ]);
  renderAt(<LibraryPage />);
  expect(await screen.findByText('2 lessons')).toBeVisible();
  expect(screen.getByText('眠い町')).not.toBeVisible(); // collapsed at first
  await userEvent.click(screen.getByRole('heading', { name: 'Stopped while being made 1' }));
  expect(screen.getByText('眠い町')).toBeVisible();
  const title = screen.getByRole('link', { name: '眠い町' });
  expect(title).toHaveAttribute('href', '/runs/run1');
  expect(screen.getByRole('cell', { name: 'aimed at N3' })).toHaveTextContent(/^N3$/);

  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Level' }), 'about N3');
  expect(screen.getByText('2 of 2 lessons')).toBeVisible();
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Status' }), 'New');
  expect(screen.getByText('1 of 2 lessons')).toBeVisible();
  expect(screen.queryByText('眠い町')).not.toBeInTheDocument();
});

it('still shows the lessons when the stopped ones cannot be loaded', async () => {
  answer('/lessons', [makeSummary()]);
  server.use(
    http.get('*/api/runs/unfinished', () =>
      HttpResponse.json({ detail: 'Busy.' }, { status: 500 }),
    ),
  );
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('link', { name: '新しい電車' })).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent('Lessons that stopped: Busy.');
});

it('has outdated lessons in a table of their own, with the lesson that replaced them', async () => {
  answer('/lessons', [
    makeSummary({ id: 'new', lesson_date: '2026-12-29', is_remake: true }),
    makeSummary({ id: 'old', title: '古い電車', status: 'done', newer_id: 'new' }),
  ]);
  answer('/runs/unfinished', [
    { run: makeRun(stopped('interrupted')), title: '眠い町', can_continue: true },
  ]);
  renderAt(<LibraryPage />);
  expect(await screen.findByRole('row', { name: /新しい電車/ })).toHaveTextContent('Remake');
  expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual([
    'Unfinished 1',
    'Outdated lessons 1',
    'Stopped while being made 1',
  ]);
  expect(screen.getByText('古い電車')).not.toBeVisible();
  await userEvent.click(screen.getByRole('heading', { name: 'Outdated lessons 1' }));
  expect(screen.getByRole('link', { name: '古い電車' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'The remake of 29 Dec 2026' })).toHaveAttribute(
    'href',
    '/lessons/new',
  );

  // The newer lesson is still named when a filter leaves it out.
  await userEvent.type(screen.getByRole('searchbox'), '古い');
  expect(screen.getByText('1 of 3 lessons')).toBeVisible();
  expect(screen.getByRole('link', { name: 'The remake of 29 Dec 2026' })).toBeVisible();
});
