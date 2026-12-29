import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { RemakeOptions } from '../../api/types';
import {
  accept,
  answer,
  makeLesson,
  makeRemakeOptions,
  renderAt,
  server,
} from '../../test/helpers';
import { LessonHeader } from './LessonHeader';

const show = (options: RemakeOptions = makeRemakeOptions()) => {
  answer('/lessons/run1/remake', options);
  const onStarted = vi.fn<(runId: string) => Promise<void>>().mockResolvedValue();
  renderAt(<LessonHeader lesson={makeLesson()} onRemakeStarted={onStarted} />);
  return onStarted;
};

const open = async () => {
  await userEvent.click(screen.getByRole('button', { name: 'Remake lesson' }));
  await screen.findByRole('radio', { name: 'N3' });
  return screen.getByRole('dialog', { name: 'Remake lesson' });
};

/** The text of the cells, without the header. */
const models = () =>
  screen
    .getAllByRole('row')
    .slice(1)
    .map((row) =>
      within(row)
        .getAllByRole('cell')
        .map((cell) => cell.textContent),
    );

it('remakes a lesson by keyboard, at another level and with the other profile', async () => {
  const started = accept('post', '/runs', { id: 'run2', resumed: false }, 202);
  const onStarted = show();
  screen.getByRole('button', { name: 'Remake lesson' }).focus();
  await userEvent.keyboard('{Enter}');
  const level = await screen.findByRole('radio', { name: 'N3' });
  expect(level).toBeChecked();
  expect(screen.getByRole('radio', { name: 'Lite' })).toBeChecked();

  screen.getByRole('button', { name: 'Close' }).focus();
  await userEvent.tab();
  expect(level).toHaveFocus();
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByRole('radio', { name: 'N2' })).toBeChecked();
  await userEvent.tab();
  expect(screen.getByRole('radio', { name: 'Lite' })).toHaveFocus();
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByRole('radio', { name: 'Main' })).toBeChecked();
  await userEvent.tab();
  expect(screen.getByRole('button', { name: 'Cancel' })).toHaveFocus();
  await userEvent.tab();
  expect(screen.getByRole('button', { name: 'Remake at N2' })).toHaveFocus();
  expect(started).toEqual([]);
  await userEvent.keyboard('{Enter}');
  await vi.waitFor(() => expect(onStarted).toHaveBeenCalledExactlyOnceWith('run2'));
  expect(started).toEqual([{ remake_lesson_id: 'run1', level: 'N2', profile: 'main' }]);
});

it('shows the old models next to those of the chosen profile, and its cost', async () => {
  show();
  const panel = await open();
  expect(models()).toEqual([
    ['Simplify', 'small', 'small'],
    ['Level check', 'medium', 'medium'],
    ['Fidelity check', 'small', 'small'],
    ['Translate', 'old', 'smallchanged'],
  ]);
  expect(panel).toHaveTextContent("AI requests from today's limit");

  await userEvent.click(screen.getByRole('radio', { name: 'Main' }));
  expect(models()).toEqual([
    ['Simplify', 'small', 'largechanged'],
    ['Level check', 'medium', 'largechanged'],
    ['Fidelity check', 'small', 'largechanged'],
    ['Translate', 'old', 'largechanged'],
  ]);
  expect(panel).toHaveTextContent('costs money');
});

it('lists only the translator for a remake at N1', async () => {
  show();
  await open();
  await userEvent.click(screen.getByRole('radio', { name: 'N1' }));
  expect(models()).toEqual([['Translate', 'old', 'smallchanged']]);
});

it('does not name models for steps that a lesson at N1 did not have', async () => {
  show(makeRemakeOptions({ level: 'N1' }));
  await open();
  await userEvent.click(screen.getByRole('radio', { name: 'N2' }));
  expect(models()[0]).toEqual(['Simplify', 'Not used at N1', 'small']);
});

it('says why a profile cannot be used, and does not start with it', async () => {
  const [, lite] = makeRemakeOptions().profiles;
  if (!lite) throw new Error('no lite');
  const main = { profile: 'main', models: {}, error: 'The main profile is not set up.' } as const;
  show(makeRemakeOptions({ profiles: [main, lite] }));
  await open();
  await userEvent.click(screen.getByRole('radio', { name: 'Main' }));
  expect(screen.getByRole('status')).toHaveTextContent('The main profile is not set up.');
  expect(models()[0]).toEqual(['Simplify', 'small', '-']);
  expect(screen.getByRole('button', { name: 'Remake at N3' })).toBeDisabled();
  await userEvent.click(screen.getByRole('radio', { name: 'Lite' }));
  expect(screen.getByRole('button', { name: 'Remake at N3' })).toBeEnabled();
});

it('stays open and says why if the remake is refused', async () => {
  accept('post', '/runs', { detail: 'Another lesson run is in progress.' }, 409);
  const onStarted = show();
  await open();
  await userEvent.click(screen.getByRole('button', { name: 'Remake at N3' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Another lesson run is in progress.');
  expect(onStarted).not.toHaveBeenCalled();
});

it('says why a lesson cannot be remade', async () => {
  server.use(
    http.get('*/api/lessons/run1/remake', () =>
      HttpResponse.json({ detail: 'The source text is missing.' }, { status: 409 }),
    ),
  );
  renderAt(<LessonHeader lesson={makeLesson()} onRemakeStarted={vi.fn()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Remake lesson' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('The source text is missing.');
  expect(screen.queryByRole('button', { name: /Remake at/ })).not.toBeInTheDocument();
});
