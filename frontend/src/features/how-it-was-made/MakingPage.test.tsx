import { screen, within } from '@testing-library/react';
import { expect, it } from 'vitest';
import { App } from '../../App';
import {
  answer,
  makeCall,
  makeDraft,
  makeMaking,
  makeRun,
  renderAt,
  stopped,
} from '../../test/helpers';

it('shows every draft with its checks, and the requests of each step', async () => {
  answer(
    '/runs/run1/making',
    makeMaking({
      drafts: [
        makeDraft({
          chosen: false,
          facts: {
            draft: 1,
            passed: false,
            numbers: ['2万'],
            names: [],
            problems: ['2万 is new.'],
          },
          fidelity: null,
        }),
        makeDraft({ index: 2 }),
      ],
      llm_calls: [
        makeCall(),
        makeCall({ outcome: 'transient_error', input_tokens: null, output_tokens: null }),
        makeCall({ node: 'curator', model: 'gemini-3.5-flash-lite' }),
      ],
    }),
  );
  renderAt(<App />, '/runs/run1');

  const first = within(await screen.findByRole('region', { name: 'Draft 1' }));
  expect(first.getByText('Fact check: failed')).toBeVisible();
  expect(first.getByText('2万 is new.')).toBeVisible();
  expect(first.getByText('Fidelity check: not run')).toBeVisible();
  expect(first.getByText('Number 2万')).toBeVisible();
  expect(screen.getByText('A clear single story.', { exact: false })).toBeVisible();

  const row = screen.getByRole('row', { name: /^Simplify/ });
  expect(
    within(row)
      .getAllByRole('cell')
      .map((cell) => cell.textContent),
  ).toEqual(['gemini-4-hydrogen', '2', '1', '100 / 50', '3.0 s']);
  expect(screen.getByRole('link', { name: 'Back to the lesson' })).toBeVisible();
  expect(screen.queryByRole('link', { name: 'View in Langfuse' })).not.toBeInTheDocument();
});

it('works for a run without a lesson, and links to its trace', async () => {
  const run = makeRun(stopped('failed'), {
    error: 'Gemini 503',
    trace_url: 'http://trace.test/1',
  });
  answer(
    '/runs/run1/making',
    makeMaking({ run, lesson_id: null, article: null, source_text: null, drafts: [] }),
  );
  renderAt(<App />, '/runs/run1');
  expect(await screen.findByText(/Gemini 503/)).toBeVisible();
  expect(screen.getByText('There is no lesson from this run.')).toBeVisible();
  expect(screen.getByRole('link', { name: 'View in Langfuse' })).toHaveAttribute(
    'href',
    'http://trace.test/1',
  );
});

it('says that a Tadoku book went through no model', async () => {
  const run = makeRun(stopped('failed'), { source: 'tadoku', error: 'tadoku.org answered 503' });
  answer('/runs/run1/making', makeMaking({ run, lesson_id: null, drafts: [], llm_calls: [] }));
  renderAt(<App />, '/runs/run1');
  expect(await screen.findByText(/no language model was used/)).toBeVisible();
  expect(screen.getByText(/answered 503/)).toBeVisible();
  for (const name of ['Drafts', 'Models and requests']) {
    expect(screen.queryByRole('heading', { name })).not.toBeInTheDocument();
  }
});
