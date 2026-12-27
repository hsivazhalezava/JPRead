import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { App } from '../../App';
import type { Making } from '../../api/types';
import {
  answer,
  makeCall,
  makeDraft,
  makeGrade,
  makeMaking,
  makeRun,
  READY,
  renderAt,
  stopped,
  instance,
} from '../../test/helpers';

const show = async (changes: Partial<Making> = {}) => {
  answer('/runs/run1/making', makeMaking(changes));
  renderAt(<App />, '/runs/run1');
  await screen.findByRole('heading', { name: 'How it was made' });
};

const step = (name: string) => {
  const steps = within(screen.getByRole('list', { name: 'Steps' }));
  const item = steps.getByText(name).closest('li');
  if (!item) throw new Error(`No step ${name}`);
  return item;
};

const twoDrafts = [
  makeDraft({
    text: '箱が2万個。',
    chosen: false,
    facts: { draft: 1, passed: false, numbers: ['2万'], names: [], problems: ['2万 is new.'] },
    fidelity: null,
  }),
  makeDraft({ index: 2 }),
];

it('shows each step with its result and requests', async () => {
  await show({
    drafts: twoDrafts,
    llm_calls: [
      makeCall(),
      makeCall({ outcome: 'transient_error', input_tokens: null, output_tokens: null }),
      makeCall({ node: 'curator', model: 'gemini-3.5-flash-lite' }),
    ],
  });
  expect(step('Simplify')).toHaveTextContent('gemini-4-hydrogen');
  expect(step('Simplify')).toHaveTextContent('2 requests1 failed3.0 s');
  expect(step('Fact check')).toHaveTextContent('1 of 2 drafts passed');
  expect(step('Split')).toHaveTextContent('One part');
  expect(step('Pick article')).toHaveTextContent('Why this one: A clear single story.');
  expect(
    screen.getByText(
      'Requests: 2 to gemini-4-hydrogen, 1 to gemini-3.5-flash-lite (1 failed). Time in requests: 4.5 s. Tokens: 200 in, 100 out.',
    ),
  ).toBeVisible();
  expect(within(step('Simplify')).getByText('Draft 2, used')).toBeVisible();
  const [first] = within(step('Simplify')).getAllByRole('listitem');
  const signs = within(instance(first, HTMLElement)).getAllByRole('img');
  expect(signs.map((sign) => sign.getAttribute('aria-label'))).toEqual([
    'Facts: failed',
    'Level: passed',
    'Fidelity: not checked',
  ]);
  expect(screen.getByRole('link', { name: 'Back to the lesson' })).toBeVisible();
  expect(screen.queryByRole('link', { name: 'View in Langfuse' })).not.toBeInTheDocument();
});

it('shows a draft with its problems marked, and what the next one fixed', async () => {
  await show({ drafts: twoDrafts });
  expect(screen.getByRole('tab', { name: 'Draft 1 facts failed' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  const panel = within(screen.getByRole('tabpanel', { name: 'Draft 1 facts failed' }));
  expect(panel.getByText('2万')).toHaveRole('mark');
  const facts = within(panel.getByRole('region', { name: 'Facts' }));
  expect(facts.getByText('✗ Failed')).toBeVisible();
  expect(facts.getByText('2万 is new.')).toBeVisible();
  expect(panel.getByRole('region', { name: 'Fidelity' })).toHaveTextContent('Not checked');
  expect(panel.getByRole('region', { name: 'Fixed in draft 2' })).toHaveTextContent('Number 2万');
});

it('moves between the tabs with the arrow keys', async () => {
  await show({ drafts: twoDrafts });
  await userEvent.click(screen.getByRole('tab', { name: /^Draft 1/ }));
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByRole('tab', { name: 'Draft 2 passed' })).toHaveFocus();
  expect(screen.getByRole('tabpanel')).toHaveTextContent('Used for the lesson.');
  await userEvent.keyboard('{End}');
  expect(screen.getByRole('tabpanel', { name: 'Original and final' })).toHaveTextContent(
    'Original, WikinewsFinal, about N3元の記事。下書き2。',
  );
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByRole('tab', { name: /^Draft 1/ })).toHaveFocus();
});

it('says why a draft that is too hard was used', async () => {
  await show({ drafts: [makeDraft({ grade: makeGrade({ passed: false }) })] });
  expect(screen.getByText(/^Used for the lesson. No draft passed every check/)).toBeVisible();
});

it('names the known words that were not counted', async () => {
  const grade = makeGrade({
    known_words: [
      { word: '握手', surface: '握手', level: 'N2' },
      { word: '競泳', surface: '競泳', level: null },
    ],
  });
  await show({ drafts: [makeDraft({ grade })] });
  expect(screen.getByRole('region', { name: 'Level' })).toHaveTextContent(
    'Note: Words you know, not counted: 握手 (N2)、競泳',
  );
});

it('names the known grammar that was not counted', async () => {
  const issue = { phrase: '行かざるを得ない', level: 'N1', suggestion: '行くしかない' };
  const grade = makeGrade({ known_grammar: [{ ...issue, pattern: '〜ざるを得ない' }] });
  await show({ drafts: [makeDraft({ grade })] });
  expect(screen.getByRole('region', { name: 'Level' })).toHaveTextContent(
    'Note: Grammar you know, not counted: 〜ざるを得ない',
  );
});

it('names the grammar above the level that was allowed', async () => {
  const issue = { phrase: '雨に加え', level: 'N2', suggestion: '雨と' };
  const grade = makeGrade({ next_level_grammar: [{ ...issue, pattern: '〜に加え' }] });
  await show({ drafts: [makeDraft({ grade })] });
  expect(screen.getByRole('region', { name: 'Level' })).toHaveTextContent(
    'Note: Grammar one level above, within the limit: 〜に加え',
  );
});

it('works for a run without a lesson, and links to its trace', async () => {
  const run = makeRun(stopped('failed'), { error: 'Gemini 503', trace_url: 'http://trace.test/1' });
  await show({
    run,
    lesson_id: null,
    next_node: 'fidelity',
    drafts: [makeDraft({ chosen: false, fidelity: null })],
  });
  expect(screen.getByText(/There is no lesson from this run. Gemini 503/)).toBeVisible();
  expect(step('Fidelity check')).toHaveTextContent('Stopped here');
  expect(step('Translate')).toHaveTextContent('Not reached');
  expect(screen.getByRole('tab', { name: 'Draft 1 not fully checked' })).toBeVisible();
  await userEvent.click(screen.getByRole('tab', { name: 'Original' }));
  expect(screen.getByRole('tabpanel')).toHaveTextContent('元の記事。');
  expect(screen.getByRole('link', { name: 'View in Langfuse' })).toHaveAttribute(
    'href',
    'http://trace.test/1',
  );
});

it('shows only the steps if it stopped before it picked a text', async () => {
  const run = makeRun(stopped('failed'), { error: 'No pasted text is waiting.' });
  const nothing = { article: null, part: null, parts_total: null, source_text: null };
  await show({ run, ...nothing, lesson_id: null, drafts: [], llm_calls: [], next_node: 'curator' });
  expect(step('Pick article')).toHaveTextContent('Stopped here');
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
});

it('has one text and no adaptation at N1', async () => {
  await show({ run: { ...makeRun(READY), target_level: 'N1' }, drafts: [] });
  expect(screen.getByText(/so there are no drafts/)).toBeVisible();
  expect(screen.getAllByRole('tab')).toHaveLength(1);
  expect(screen.getByRole('tabpanel', { name: 'Text' })).toHaveTextContent('元の記事。');
  expect(screen.queryByText('Simplify')).not.toBeInTheDocument();
});

it('says that a Tadoku book went through no model', async () => {
  const run = makeRun(stopped('failed'), { source: 'tadoku', error: 'tadoku.org answered 503' });
  await show({
    run,
    lesson_id: null,
    source_text: null,
    drafts: [],
    llm_calls: [],
    next_node: 'package',
  });
  expect(screen.getByText(/no language model was used/)).toBeVisible();
  expect(screen.getByText(/answered 503/)).toBeVisible();
  expect(step('Download')).toHaveTextContent('Stopped here');
  expect(screen.queryByText(/^Requests:/)).not.toBeInTheDocument();
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
});
