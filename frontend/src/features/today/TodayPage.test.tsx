import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { AppStatus, Today } from '../../api/types';
import {
  accept,
  answer,
  FakeEventSource,
  makeLesson,
  makeRemakeOptions,
  makeRun,
  makeStatus,
  makeSummary,
  READY,
  renderAt,
  RUNNING,
  server,
  stopped,
  instance,
} from '../../test/helpers';
import { App } from '../../App';
import { TodayPage } from './TodayPage';

const DATE = '2026-12-18';

/** The stream is opened just after the progress appears on screen. */
const openStream = () => {
  return vi.waitFor(() => {
    const source = FakeEventSource.instances.at(-1);
    if (!source) throw new Error('No event stream was opened.');
    return source;
  });
};

const show = (today: () => Today, status: AppStatus = makeStatus(), url = '/') => {
  answer('/lessons/today', today);
  answer('/status', status);
  renderAt(<TodayPage />, url);
};

it('makes the first lesson of the day and opens it', async () => {
  let today: Today = { date: DATE, lesson: null, run: null };
  const started = accept('post', '/runs', { id: 'run1', resumed: false }, 202);
  show(() => today);

  const button = await screen.findByRole('button', { name: "Make today's lesson" });
  // Only the run itself says that it is running: the page must not wait for the next reload.
  answer('/runs/run1', makeRun(RUNNING));
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(started).toEqual([{ source: 'wikinews' }]);

  today = { date: DATE, lesson: makeLesson(), run: makeRun(READY) };
  const source = await openStream();
  source.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByRole('heading', { name: '新しい電車' })).toBeVisible();
  expect(screen.getByRole('link', { name: 'Make another lesson' })).toBeVisible();
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
});

it('shows the new lesson only, from its first step, when another one is made', async () => {
  let today: Today = { date: DATE, lesson: makeLesson(), run: makeRun(READY) };
  const started = accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  answer('/runs/run2', makeRun(RUNNING, { id: 'run2' }));
  show(() => today, makeStatus(), '/?step=translate');

  await userEvent.click(await screen.findByRole('link', { name: 'Make another lesson' }));
  expect(screen.getByRole('link', { name: "Back to today's lesson" })).toHaveAttribute('href', '/');
  const button = screen.getByRole('button', { name: 'Make another lesson' });
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(started).toEqual([{ new_run: true, source: 'wikinews' }]);
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: '新しい電車' })).toHaveAttribute('href', '/lessons/run1');

  today = {
    date: DATE,
    lesson: makeLesson({ id: 'run2', title: '古い駅' }),
    run: makeRun(READY, { id: 'run2' }),
  };
  const source = await openStream();
  source.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByRole('heading', { name: '古い駅' })).toBeVisible();
  expect(screen.queryByText('新しい電車')).not.toBeInTheDocument();
  expect(screen.getByRole('region', { name: 'Listen' })).toBeVisible();
});

it('links to the earlier lesson when a later run failed', async () => {
  const run = makeRun(stopped('failed'), { id: 'run2', error: 'Gemini 503' });
  show(() => ({ date: DATE, lesson: makeLesson(), run }));
  expect(await screen.findByText('Gemini 503')).toBeVisible();
  expect(screen.queryByRole('article')).not.toBeInTheDocument();
  expect(screen.getByRole('link', { name: '新しい電車' })).toHaveAttribute('href', '/lessons/run1');
});

it('does not start a lesson while something is missing', async () => {
  const status = makeStatus({ llm_ready: false, llm_error: 'API_KEY_FREE is not set.' });
  show(() => ({ date: DATE, lesson: null, run: null }), status);
  expect(await screen.findByText(/API_KEY_FREE/)).toBeVisible();
  expect(screen.getByRole('button', { name: "Make today's lesson" })).toBeDisabled();
});

it('shows why a lesson could not be started', async () => {
  accept('post', '/runs', { detail: 'A run is in progress.' }, 409);
  show(() => ({ date: DATE, lesson: null, run: null }));
  const button = await screen.findByRole('button', { name: "Make today's lesson" });
  await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
  await userEvent.click(button);
  expect(await screen.findByRole('alert')).toHaveTextContent('A run is in progress.');
});

it('keeps what is on screen when a reload fails, and offers to try again', async () => {
  show(() => ({ date: DATE, lesson: makeLesson(), run: makeRun(RUNNING, { id: 'run2' }) }));
  expect(await screen.findByRole('link', { name: '新しい電車' })).toBeVisible();

  server.use(http.get('*/api/lessons/today', () => HttpResponse.error()));
  const source = await openStream();
  source.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByText(/The server does not answer/)).toBeVisible();
  expect(screen.getByRole('link', { name: '新しい電車' })).toBeVisible();

  const lesson = makeLesson({ id: 'run2', title: '古い駅' });
  answer('/lessons/today', { date: DATE, lesson, run: makeRun(READY, { id: 'run2' }) });
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('heading', { name: '古い駅' })).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('opens a Tadoku book also when adapted lessons cannot be made yet', async () => {
  const status = makeStatus({ llm_ready: false, llm_error: 'API_KEY_FREE is not set.' });
  const started = accept('post', '/runs', { id: 'run1', resumed: false }, 202);
  answer('/runs/run1', makeRun(RUNNING, { source: 'tadoku' }));
  show(() => ({ date: DATE, lesson: null, run: null }), status);

  const source = await screen.findByRole('combobox', { name: 'Source' });
  await userEvent.selectOptions(source, 'Tadoku');
  await userEvent.click(screen.getByRole('button', { name: "Make today's lesson" }));
  expect(await screen.findByText('Pick book')).toBeVisible();
  expect(started).toEqual([{ source: 'tadoku' }]);
});

it.each([
  { missing: 'scp', possible: 'Wikinews', blocked: 'SCP Foundation Japan' },
  { missing: 'wikinews', possible: 'SCP Foundation Japan', blocked: 'Wikinews' },
] as const)(
  'without the $missing archive, $possible lessons can be made and $blocked ones cannot',
  async ({ missing, possible, blocked }) => {
    const { setup } = makeStatus();
    const status = makeStatus({ setup: { ...setup, missing: [missing] } });
    show(() => ({ date: DATE, lesson: null, run: null }), status);
    const source = await screen.findByRole('combobox', { name: 'Source' });
    const button = screen.getByRole('button', { name: "Make today's lesson" });

    await userEvent.selectOptions(source, possible);
    await expect.poll(() => button.hasAttribute('disabled')).toBe(false);
    await userEvent.selectOptions(source, blocked);
    expect(button).toBeDisabled();
  },
);

it('shows the setup only if the chosen source needs something', async () => {
  const { setup } = makeStatus();
  const status = makeStatus({ setup: { ...setup, missing: ['scp'] } });
  show(() => ({ date: DATE, lesson: null, run: null }), status);
  expect(await screen.findByRole('heading', { name: 'What happens next' })).toBeVisible();
  await chooseSource('SCP Foundation Japan');
  expect(screen.getByRole('region', { name: 'Setup' })).toHaveTextContent('SCP stories✗ Missing');
  expect(screen.getByRole('heading', { name: 'Getting ready' })).toBeVisible();
  await chooseSource('Tadoku');
  expect(screen.queryByRole('region', { name: 'Setup' })).not.toBeInTheDocument();
});

it('offers only a new lesson when the last run cannot continue', async () => {
  show(() => ({ date: DATE, lesson: null, run: makeRun(stopped('failed', false)) }));
  const makeNew = await screen.findByRole('button', { name: 'Make a new lesson' });
  await expect.poll(() => makeNew.hasAttribute('disabled')).toBe(false);
  expect(screen.queryByRole('button', { name: 'Try again' })).not.toBeInTheDocument();
});

it('makes the new lesson after a failed one from the chosen source', async () => {
  const started = accept('post', '/runs', { id: 'run1', resumed: false }, 202);
  answer('/runs/run1', makeRun(RUNNING, { source: 'tadoku' }));
  show(() => ({ date: DATE, lesson: null, run: makeRun(stopped('failed')) }));

  const source = await screen.findByRole('combobox', { name: 'Source' });
  await userEvent.selectOptions(source, 'Tadoku');
  await userEvent.click(screen.getByRole('button', { name: 'Make a new lesson' }));
  await screen.findByText('Pick book');
  expect(started).toEqual([{ new_run: true, source: 'tadoku' }]);
});

it.each([
  { stoppedSource: 'wikinews', chosen: 'Tadoku', canResume: false },
  { stoppedSource: 'tadoku', chosen: 'Wikinews', canResume: true },
])(
  'without a key, a stopped $stoppedSource run can be resumed: $canResume',
  async ({ stoppedSource, chosen, canResume }) => {
    const run = makeRun(stopped('interrupted'), { source: stoppedSource });
    show(() => ({ date: DATE, lesson: null, run }), makeStatus({ llm_ready: false }));

    const source = await screen.findByRole('combobox', { name: 'Source' });
    await userEvent.selectOptions(source, chosen);
    const resume = instance(screen.getByRole('button', { name: 'Resume' }), HTMLButtonElement);
    const makeNew = instance(
      screen.getByRole('button', { name: 'Make a new lesson' }),
      HTMLButtonElement,
    );
    expect([resume.disabled, makeNew.disabled]).toEqual([!canResume, canResume]);
  },
);

const chooseSource = async (name: string) => {
  const source = await screen.findByRole('combobox', { name: 'Source' });
  await userEvent.selectOptions(source, name);
};

it.each([
  { when: 'there is a lesson', run: makeRun(READY), lesson: makeLesson() },
  { when: 'there is none yet', run: null, lesson: null },
  { when: 'the last run failed', run: makeRun(stopped('failed')), lesson: null },
])('asks for the text when Pasted text is chosen and $when', async ({ run, lesson }) => {
  answer('/paste', () => null);
  const pasted = accept('post', '/paste', { article_id: 'paste:1' }, 201);
  const started = accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  answer('/runs/run2', makeRun(RUNNING, { id: 'run2', source: 'paste' }));
  const { setup } = makeStatus();
  // The archives of the other sources are not needed.
  const status = makeStatus({ setup: { ...setup, missing: ['wikinews', 'scp'] } });
  show(() => ({ date: DATE, lesson, run }), status, '/?new=1');
  await chooseSource('Pasted text');

  // Without a text there is nothing to start.
  const make = await screen.findByRole('button', { name: 'Make a lesson from this text' });
  expect(make).toBeDisabled();
  await userEvent.type(screen.getByLabelText('Title'), '日記');
  await userEvent.type(screen.getByLabelText('Japanese text'), '駅に行った。');
  await userEvent.click(make);
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(pasted).toEqual([{ title: '日記', text: '駅に行った。' }]);
  expect(started).toEqual([{ source: 'paste', new_run: true }]);
});

it('asks for the waiting text only when Pasted text is chosen', async () => {
  let requests = 0;
  answer('/paste', () => {
    requests += 1;
    return null;
  });
  show(() => ({ date: DATE, lesson: null, run: null }));
  await waitFor(() =>
    expect(screen.getByRole('button', { name: "Make today's lesson" })).toBeEnabled(),
  );
  expect(requests).toBe(0);
  await chooseSource('Pasted text');
  await waitFor(() => expect(requests).toBe(1));
});

it('offers the pasted text that has parts left', async () => {
  answer('/paste', { title: '長い話', part: 2, parts_total: 3 });
  const started = accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  answer('/runs/run2', makeRun(RUNNING, { id: 'run2', source: 'paste' }));
  show(() => ({ date: DATE, lesson: makeLesson(), run: makeRun(READY) }), makeStatus(), '/?new=1');
  await chooseSource('Pasted text');
  expect(await screen.findByText('長い話')).toBeVisible();
  expect(screen.getByText('Part 2 of 3')).toBeVisible();

  expect(screen.getByText(/Part 1 is already a lesson/)).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: 'Paste a different text' }));
  expect(screen.getByRole('button', { name: 'Make a lesson from this text' })).toBeDisabled();
  expect(screen.getByLabelText('Japanese text')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  await userEvent.click(screen.getByRole('button', { name: 'Make a lesson from part 2' }));
  expect(await screen.findByRole('heading', { name: 'Making the lesson' })).toBeVisible();
  expect(started).toEqual([{ source: 'paste', new_run: true }]);
});

it("remakes today's lesson, shows the progress and opens the new one", async () => {
  let today: Today = { date: DATE, lesson: makeLesson(), run: makeRun(READY) };
  answer('/lessons/run1/remake', makeRemakeOptions());
  accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  const remake = { id: 'run2', is_remake: true, remade_from_id: 'run1' };
  answer('/runs/run2', makeRun(RUNNING, remake));
  show(() => today, makeStatus(), '/?step=read');
  await userEvent.click(await screen.findByRole('button', { name: 'Show lesson details' }));
  await userEvent.click(screen.getByRole('button', { name: 'Remake lesson' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Remake at N3' }));
  expect(await screen.findByRole('heading', { name: 'Remaking the lesson' })).toBeVisible();

  const lesson = makeLesson({ id: 'run2', title: '古い駅', is_remake: true });
  today = { date: DATE, lesson, run: makeRun(READY, remake) };
  const source = await openStream();
  source.send({ seq: 1, type: 'status', status: 'ready', error: null, resets_at: null });
  source.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByRole('heading', { name: '古い駅' })).toBeVisible();
});

it('opens the stopped lessons in the Library when a remake stops', async () => {
  const remake = { is_remake: true, error: 'The model is overloaded.' };
  answer('/lessons/today', { date: DATE, lesson: null, run: makeRun(RUNNING, remake) });
  answer('/status', makeStatus());
  answer('/lessons', [makeSummary()]);
  answer('/runs/unfinished', [
    { run: makeRun(stopped('failed'), remake), title: '古い駅', can_continue: true },
  ]);
  renderAt(<App />);
  const source = await openStream();
  source.send({ seq: 1, type: 'status', status: 'failed', error: 'Outage', resets_at: null });
  source.drop(FakeEventSource.CONNECTING);
  expect(await screen.findByText('The model is overloaded.')).toBeVisible();
  expect(screen.getByRole('row', { name: /古い駅 Remake/ })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Try again' })).toBeEnabled();
});
