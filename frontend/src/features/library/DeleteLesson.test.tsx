import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, expect, it } from 'vitest';
import type { LessonSummary } from '../../api/types';
import { answer, makeRun, makeSummary, renderAt, server, stopped } from '../../test/helpers';
import { LibraryPage } from './LibraryPage';

beforeEach(() => answer('/runs/unfinished', []));

/** Answer DELETE requests for lessons, and collect them. */
const acceptDelete = (reply = () => new HttpResponse(null, { status: 204 })) => {
  const received: string[] = [];
  server.use(
    http.delete('*/api/lessons/:id', ({ request }) => {
      const { pathname, search } = new URL(request.url);
      received.push(pathname + search);
      return reply();
    }),
  );
  return received;
};

const openLibrary = async (...lessons: LessonSummary[]) => {
  answer('/lessons', lessons);
  renderAt(<LibraryPage />);
  await screen.findAllByRole('table');
};

const LONG = { article_id: 'paste:1', source: 'paste', title: '長い話', parts_total: 3 } as const;

it('deletes nothing when Enter is pressed twice, or Escape', async () => {
  const sent = acceptDelete();
  await openLibrary(makeSummary());
  const open = screen.getByRole('button', { name: 'Delete 新しい電車' });
  open.focus();
  await userEvent.keyboard('{Enter}');
  const dialog = screen.getByRole('dialog', { name: 'Delete this lesson?' });
  expect(within(dialog).getByText('新しい電車')).toBeVisible();
  expect(within(dialog).getByText('This cannot be undone.')).toBeVisible();
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toHaveFocus();
  await userEvent.keyboard('{Enter}');
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();

  await userEvent.click(open);
  // jsdom does not close a dialog on Escape. A browser does, and then sends this event.
  screen.getByRole<HTMLDialogElement>('dialog').close();
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(sent).toEqual([]);
  expect(screen.getByRole('link', { name: '新しい電車' })).toBeVisible();
});

it('deletes a lesson by keyboard, with what was typed in this browser', async () => {
  localStorage.setItem('translations:run1', '{}');
  localStorage.setItem('translations:run2', '{}');
  const sent = acceptDelete();
  const other = makeSummary({ id: 'run2', article_id: 'wikinews:2', title: '駅' });
  await openLibrary(makeSummary(), other);
  screen.getByRole('button', { name: 'Delete 新しい電車' }).focus();
  await userEvent.keyboard('{Enter}');
  await userEvent.tab({ shift: true });
  expect(screen.getByRole('button', { name: 'Delete lesson' })).toHaveFocus();
  answer('/lessons', [other]);
  await userEvent.keyboard('{Enter}');

  const note = await screen.findByText(/^Deleted:/);
  expect(note).toHaveTextContent('Deleted: 新しい電車');
  expect(note).toHaveFocus();
  expect(sent).toEqual(['/api/lessons/run1?offer_again=false']);
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByRole('link', { name: '新しい電車' })).not.toBeInTheDocument(),
  );
  expect(screen.getByRole('link', { name: '駅' })).toBeVisible();
  expect(localStorage.getItem('translations:run1')).toBeNull();
  expect(localStorage.getItem('translations:run2')).toBe('{}');
});

it('lists the lessons of all parts, also those a filter hides, and removes them together', async () => {
  const sent = acceptDelete();
  answer('/runs/unfinished', [
    { run: makeRun(stopped('interrupted')), title: '長い話', can_continue: true },
  ]);
  await openLibrary(
    makeSummary({ ...LONG, id: 'b', part: 2, status: 'new' }),
    makeSummary({ ...LONG, id: 'a', part: 1, status: 'done' }),
  );
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Status' }), 'New');
  await userEvent.click(screen.getByRole('button', { name: 'Delete 長い話, part 2' }));
  const dialog = screen.getByRole('dialog', { name: 'Delete 2 lessons?' });
  const parts = within(dialog).getByRole('list', { name: 'Lessons of this text' });
  expect(
    within(parts)
      .getAllByRole('listitem')
      .map((li) => li.textContent),
  ).toEqual(['Part 1 of 3, 18 Dec 2026, Done', 'Part 2 of 3, 18 Dec 2026, New']);
  expect(dialog).toHaveTextContent(
    'The text you pasted is erased too. Its other parts will not be made.',
  );
  answer('/lessons', []);
  answer('/runs/unfinished', []);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete 2 lessons' }));
  // Nothing is left, also not the stopped lesson.
  expect(await screen.findByRole('heading', { name: 'No lessons yet' })).toBeVisible();
  expect(sent).toEqual(['/api/lessons/b?offer_again=false']);
});

it('deletes one of two versions alone, and says that the other one stays', async () => {
  localStorage.setItem('translations:old', '{}');
  localStorage.setItem('translations:new', '{}');
  const sent = acceptDelete();
  const old = makeSummary({ ...LONG, id: 'old', part: 1 });
  const partTwo = makeSummary({ ...LONG, id: 'two', part: 2 });
  const remake = makeSummary({ ...LONG, id: 'new', part: 1, lesson_date: '2026-12-29' });
  await openLibrary(remake, old, partTwo);
  const row = screen.getByRole('row', { name: /29 Dec 2026/ });
  await userEvent.click(within(row).getByRole('button', { name: 'Delete 長い話, part 1' }));
  const dialog = screen.getByRole('dialog', { name: 'Delete this lesson?' });
  expect(dialog).toHaveTextContent('Only this version is deleted.');
  expect(dialog).toHaveTextContent('Remakes started from this lesson');
  expect(within(dialog).queryByRole('switch')).not.toBeInTheDocument();
  expect(within(dialog).queryByRole('list', { name: 'Lessons of this text' })).toBeNull();

  answer('/lessons', [old, partTwo]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete lesson' }));
  await screen.findByText(/^Deleted:/);
  expect(sent).toEqual(['/api/lessons/new?offer_again=false']);
  expect(localStorage.getItem('translations:new')).toBeNull();
  expect(localStorage.getItem('translations:old')).toBe('{}');
});

it('offers the text again only if asked to, each time anew', async () => {
  const sent = acceptDelete();
  await openLibrary(makeSummary({ ...LONG, part: 1 }));
  const open = screen.getByRole('button', { name: 'Delete 長い話, part 1' });
  await userEvent.click(open);
  await userEvent.click(screen.getByRole('switch', { name: 'Offer this text again' }));
  await userEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  await userEvent.click(open);
  const offer = screen.getByRole('switch', { name: 'Offer this text again' });
  expect(offer).toHaveAttribute('aria-checked', 'false');

  await userEvent.click(offer);
  expect(offer).toHaveAccessibleDescription(
    'The text you pasted is kept and waits for a new lesson, from its first part.',
  );
  await userEvent.click(screen.getByRole('button', { name: 'Delete lesson' }));
  await screen.findByText(/^Deleted:/);
  expect(sent).toEqual(['/api/lessons/run1?offer_again=true']);
});

it('says why nothing is deleted while a lesson is being made', async () => {
  localStorage.setItem('translations:run1', '{}');
  const detail = 'A lesson is being made. Delete this one when that has ended.';
  acceptDelete(() => HttpResponse.json({ detail }, { status: 409 }));
  await openLibrary(makeSummary());
  await userEvent.click(screen.getByRole('button', { name: 'Delete 新しい電車' }));
  await userEvent.click(screen.getByRole('button', { name: 'Delete lesson' }));

  expect(await screen.findByRole('alert')).toHaveTextContent(detail);
  expect(screen.getByRole('dialog')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Delete lesson' })).toBeEnabled();
  expect(localStorage.getItem('translations:run1')).toBe('{}');
});

it('says what goes with a book', async () => {
  await openLibrary(makeSummary({ source: 'tadoku', book_level: 2, target_level: null }));
  await userEvent.click(screen.getByRole('button', { name: 'Delete 新しい電車' }));
  const dialog = screen.getByRole('dialog');
  expect(dialog).toHaveTextContent('The PDF and the narration');
  expect(dialog).not.toHaveTextContent('coach');
  expect(within(dialog).getByRole('switch', { name: 'Offer this book again' })).toBeVisible();
});
