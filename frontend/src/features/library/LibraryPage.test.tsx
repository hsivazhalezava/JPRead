import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, expect, it } from 'vitest';
import { answer, makeSummary, renderAt, server } from '../../test/helpers';
import { LibraryPage } from './LibraryPage';

beforeEach(() => answer('/runs/unfinished', []));

it('lists lessons and filters them by level', async () => {
  server.use(
    http.get('*/api/lessons', ({ request }) => {
      const level = new URL(request.url).searchParams.get('level');
      return HttpResponse.json(level === 'N2' ? [] : [makeSummary({ audio: 'none' })]);
    }),
  );
  renderAt(<LibraryPage />);
  const link = await screen.findByRole('link', { name: '新しい電車' });
  expect(link).toHaveAttribute('href', '/lessons/run1');
  expect(screen.getByText('1 lesson')).toBeVisible();
  expect(screen.getByText('No audio')).toBeVisible();
  expect(screen.getByText('Originally published 12 March 2011')).toBeVisible();

  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Level' }), 'N2');
  expect(await screen.findByText('No lessons match these filters.')).toBeVisible();
});

it('says what to do when there are no lessons', async () => {
  server.use(http.get('*/api/lessons', () => HttpResponse.json([])));
  renderAt(<LibraryPage />);
  expect(await screen.findByText(/No lessons yet/)).toBeVisible();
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

it.each([0, 3])('shows a book of level %i without a target and an estimate', async (level) => {
  answer('/lessons', [
    makeSummary({ source: 'tadoku', target_level: null, estimated_level: null, book_level: level }),
  ]);
  renderAt(<LibraryPage />);
  const row = await screen.findByRole('row', { name: new RegExp(`Tadoku Level ${level}`) });
  expect(row).not.toHaveTextContent(/target|estimated/);
});
