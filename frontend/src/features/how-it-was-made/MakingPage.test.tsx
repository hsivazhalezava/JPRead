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
  RUNNING,
  stopped,
} from '../../test/helpers';

const show = async (changes: Partial<Making> = {}) => {
  answer('/runs/run1/making', makeMaking(changes));
  renderAt(<App />, '/runs/run1');
  await screen.findByRole('heading', { name: 'How it was made' });
};

const node = (name: RegExp) => screen.getByRole('button', { name });
const details = () => screen.getByRole('region', { name: 'Selected step' });
const openTab = (name: RegExp) => userEvent.click(screen.getByRole('tab', { name }));

const twoDrafts = [
  makeDraft({
    text: '箱が2万個。',
    chosen: false,
    facts: { draft: 1, passed: false, numbers: ['2万'], names: [], problems: ['2万 is new.'] },
    fidelity: null,
  }),
  makeDraft({ index: 2 }),
];

it('shows the path of the lesson, and the details of the selected step', async () => {
  await show({
    drafts: twoDrafts,
    llm_calls: [
      makeCall({ node: 'curator', model: 'gemini-3.5-flash-lite' }),
      makeCall({ draft: 1, outcome: 'transient_error', input_tokens: null, output_tokens: null }),
      makeCall({ draft: 1 }),
      makeCall({ draft: 2 }),
    ],
  });
  expect(screen.getByText('✓ Lesson made from draft 2')).toBeVisible();
  expect(screen.getByText('4 requests')).toBeVisible();
  expect(screen.getByRole('link', { name: 'Back to the lesson' })).toBeVisible();
  expect(screen.queryByRole('link', { name: 'Trace in Langfuse' })).not.toBeInTheDocument();
  expect(
    screen.getByText('Fact check failed: back to Simplify with the problems found'),
  ).toBeVisible();
  expect(screen.getByText('Draft 3 not needed: draft 2 passed every check.')).toBeVisible();

  // What failed is selected at first.
  expect(node(/^Fact check, draft 1: Failed, code$/)).toHaveAttribute('aria-pressed', 'true');
  expect(node(/^Fidelity check, draft 1: Not reached$/)).toBeVisible();
  await userEvent.click(node(/^Simplify, draft 1: Done, gemini-4-hydrogen$/));
  expect(details()).toHaveTextContent('Requests2 (1 failed)');
  expect(details()).toHaveTextContent('Time in requests3.0 s');
  expect(details()).toHaveTextContent('Tokens150');

  await userEvent.click(node(/^Pick article: Done/));
  expect(details()).toHaveTextContent('Why this oneA clear single story.');
  expect(within(details()).getByRole('link', { name: 'Original text on Wikinews' })).toBeVisible();
});

it('has no author or licence for a pasted text, which has only placeholders', async () => {
  const article = { id: 'p', title: '日記', author: 'unknown', url: null, published_on: null };
  await show({
    run: makeRun(READY, { source: 'paste' }),
    article: { ...article, licence: 'private', content_tags: [] },
    curator_reason: 'You pasted it.',
    llm_calls: [],
  });
  const terms = within(details()).getAllByRole('term');
  expect(terms.map((term) => term.textContent)).toEqual(['Text', 'Requests', 'Why this one']);
});

it('says so if it is not known which draft a request was for', async () => {
  await show({ llm_calls: [makeCall({ draft: null })] });
  await userEvent.click(node(/^Simplify, draft 1/));
  expect(details()).toHaveTextContent('It is not known which ones were for this draft.');
});

it('opens a draft from the graph, with its problems marked and what the next one fixed', async () => {
  await show({ drafts: twoDrafts });
  await userEvent.click(node(/^Open draft 1: Not used$/));
  const tab = screen.getByRole('tab', { name: 'Draft 1 facts failed' });
  expect(tab).toHaveAttribute('aria-selected', 'true');
  expect(tab).toHaveFocus();
  const panel = within(screen.getByRole('tabpanel'));
  expect(panel.getByText('2万')).toHaveRole('mark');
  expect(panel.getByRole('region', { name: 'Facts' })).toHaveTextContent('2万 is new.');
  expect(panel.getByRole('list', { name: 'Checks' })).toHaveTextContent(
    'Facts ✗ FailedLevel ✓ PassedFidelity – Not checked',
  );
  expect(panel.getByText('Fixed in draft 2:').parentElement).toHaveTextContent('Number 2万');
});

it('keeps the selected step while a draft is open', async () => {
  await show({ drafts: twoDrafts });
  await userEvent.click(node(/^Level check, draft 2/));
  await userEvent.click(
    screen.getByRole('button', { name: 'Open draft 2 for all checks and its text' }),
  );
  expect(screen.getByRole('tabpanel', { name: 'Draft 2 used' })).toBeVisible();
  await openTab(/^Pipeline/);
  expect(node(/^Level check, draft 2/)).toHaveAttribute('aria-pressed', 'true');
});

it('moves between the tabs with the arrow keys', async () => {
  await show({ drafts: twoDrafts });
  await openTab(/^Draft 2/);
  await userEvent.keyboard('{ArrowRight}');
  expect(screen.getByRole('tab', { name: 'Original and final' })).toHaveFocus();
  expect(screen.getByRole('tabpanel')).toHaveTextContent(
    'Original, WikinewsFinal, about N3元の記事。下書き2。',
  );
  await userEvent.keyboard('{Home}');
  expect(screen.getByRole('tab', { name: 'Pipeline' })).toHaveFocus();
});

it('adds up the requests of each model', async () => {
  await show({
    llm_calls: [
      makeCall({ node: 'curator' }),
      makeCall({ draft: 1 }),
      makeCall({ node: 'grammar_check', draft: 1, model: 'gemini-helium', input_tokens: 5000 }),
    ],
  });
  await openTab(/^Requests/);
  const rows = screen.getAllByRole('row').map((row) => row.textContent);
  expect(rows.slice(1)).toEqual([
    'gemini-4-hydrogenPick article, Simplify23.0 s300',
    'gemini-heliumLevel check11.5 s5,050',
    'Total34.5 s5,350',
  ]);
});

it('says why a draft that is too hard was used', async () => {
  await show({ drafts: [makeDraft({ grade: makeGrade({ passed: false }) })] });
  expect(screen.getByText('! Harder than requested: no draft passed every check')).toBeVisible();
  await openTab(/^Draft 1/);
  expect(screen.getByText('Used: the easiest draft that passed the fidelity check')).toBeVisible();
});

it('lists what the level check counted and what it did not', async () => {
  const issue = { phrase: '雨に加え', level: 'N2', suggestion: '雨と' };
  const grade = makeGrade({
    stage: 'code',
    known_words: [
      { word: '握手', surface: '握手', level: 'N2' },
      { word: '競泳', surface: '競泳', level: null },
    ],
    known_grammar: [{ ...issue, pattern: '〜ざるを得ない' }],
    next_level_grammar: [{ ...issue, pattern: '〜に加え' }],
  });
  await show({ drafts: [makeDraft({ grade })] });
  await openTab(/^Draft 1/);
  const level = within(screen.getByRole('region', { name: 'Level' }));
  const list = (name: string) => level.getByRole('list', { name });
  expect(level.getByText('Grammar was not checked.')).toBeVisible();
  expect(list('Words you know, not counted')).toHaveTextContent('握手 N2競泳');
  expect(list('Grammar you know, not counted')).toHaveTextContent('〜ざるを得ない N2');
  expect(list('Grammar one level above, within the limit')).toHaveTextContent('〜に加え N2');
  expect(level.queryByRole('list', { name: /^Words above/ })).not.toBeInTheDocument();
});

it('explains what is not faithful to the source', async () => {
  const issue = { kind: 'number', source_quote: '15mを超える', draft_quote: '15m以上' };
  const omission = { kind: 'omission', source_quote: '', draft_quote: '' };
  const fidelity = {
    draft: 1,
    passed: false,
    issues: [
      { ...issue, explanation: 'Not the same.', severity: 'major' as const },
      { ...omission, explanation: 'No ending.', severity: 'minor' as const },
    ],
    problems: [],
  };
  await show({ drafts: [makeDraft({ chosen: false, fidelity })] });
  await openTab(/^Draft 1/);
  const items = within(screen.getByRole('region', { name: 'Fidelity' })).getAllByRole('listitem');
  expect(items.map((item) => item.textContent)).toEqual([
    'Not faithful to the source, number: 15m以上 (source: 15mを超える). Not the same.',
    'Minor difference from the source, omission: Missing from the text. No ending.',
  ]);
});

it('works for a run without a lesson, and links to its trace', async () => {
  const run = makeRun(stopped('failed'), { error: 'Gemini 503', trace_url: 'http://trace.test/1' });
  await show({
    run,
    lesson_id: null,
    next_node: 'fidelity',
    drafts: [makeDraft({ chosen: false, fidelity: null })],
  });
  expect(screen.getByText('■ Stopped: no lesson made')).toBeVisible();
  expect(
    screen.getByText(/^Stopped at draft 1, fidelity check\. No lesson was made\./),
  ).toBeVisible();
  expect(screen.getByText('Gemini 503')).toBeVisible();
  expect(node(/^Fidelity check, draft 1: Stopped here/)).toHaveAttribute('aria-pressed', 'true');
  expect(node(/^Translate: Not reached/)).toBeVisible();
  expect(screen.getByText('Draft 2: not reached.')).toBeVisible();
  expect(screen.getByRole('link', { name: 'Trace in Langfuse' })).toHaveAttribute(
    'href',
    'http://trace.test/1',
  );
  await openTab(/^Original and final/);
  expect(screen.getByRole('tabpanel')).toHaveTextContent('元の記事。');
  expect(screen.getByText(/the run stopped before it was made/)).toBeVisible();
});

it('shows a draft that is being written', async () => {
  const hard = makeDraft({ chosen: false, grade: makeGrade({ passed: false }), fidelity: null });
  await show({ run: makeRun(RUNNING), lesson_id: null, next_node: 'simplifier', drafts: [hard] });
  expect(screen.getByRole('link', { name: 'Follow it on Today' })).toBeVisible();
  expect(node(/^Simplify, draft 2: Working/)).toBeVisible();
  expect(screen.queryByRole('tab', { name: /^Draft 2/ })).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /^Open draft 2/ })).not.toBeInTheDocument();
});

it('shows only the pipeline if it stopped before it picked a text', async () => {
  const run = makeRun(stopped('failed'), { error: 'No pasted text is waiting.' });
  const nothing = { article: null, part: null, parts_total: null, source_text: null };
  await show({ run, ...nothing, lesson_id: null, drafts: [], llm_calls: [], next_node: 'curator' });
  expect(node(/^Pick article: Stopped here/)).toBeVisible();
  expect(screen.getAllByRole('tab')).toHaveLength(1);
});

it('has one text and no drafts at N1', async () => {
  await show({ run: { ...makeRun(READY), target_level: 'N1' }, drafts: [] });
  expect(screen.getByText('✓ Lesson made from the original text')).toBeVisible();
  expect(screen.getByText(/^Skipped at N1/)).toBeVisible();
  expect(screen.queryByRole('button', { name: /^Simplify/ })).not.toBeInTheDocument();
  await openTab(/^Original text/);
  expect(screen.getByRole('tabpanel')).toHaveTextContent('元の記事。');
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
  expect(node(/^Download: Stopped here, tadoku.org$/)).toBeVisible();
  expect(screen.queryByText('Simplify and check')).not.toBeInTheDocument();
  expect(screen.queryByText('0 drafts')).not.toBeInTheDocument();
});
