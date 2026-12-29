import { fireEvent, screen, within, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { Lesson, ProgressChange, CoachVerdict, SentenceFeedback } from '../../api/types';
import {
  accept,
  makeKnownGrammar,
  makeLesson,
  makeSentences,
  renderAt,
  server,
} from '../../test/helpers';
import { LessonView } from './LessonView';
import readStyles from './ReadStep.module.css';

const show = (lesson: Lesson, url = '/') =>
  renderAt(<LessonView lesson={lesson} onLessonChange={vi.fn()} onRemakeStarted={vi.fn()} />, url);

/** The side columns are hidden at first. */
const openColumn = (name: string) => userEvent.click(screen.getByRole('switch', { name }));

it('hides the text in Listen and shows where the article comes from', async () => {
  show(makeLesson());
  expect(screen.getByRole('region', { name: 'Player' })).toBeVisible();
  expect(screen.queryByText('発表')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Show lesson details' }));
  expect(screen.getByText(/Originally published/)).toHaveTextContent(
    'Originally published 12 March 2011 (15 years ago)',
  );
  expect(screen.getByText(/CC BY 4.0/)).toBeVisible();
  expect(screen.getByRole('link', { name: 'How it was made' })).toHaveAttribute(
    'href',
    '/runs/run1',
  );
});

it('has the credits at the end of the content that scrolls, in every step', async () => {
  show(makeLesson());
  const credits = () => screen.getByText(/CC BY 4.0/);
  expect(screen.getByRole('region', { name: 'Listen' })).toContainElement(credits());
  for (const step of ['2. Read', '3. Translate']) {
    await userEvent.click(screen.getByRole('button', { name: step }));
    expect(credits().closest('[data-step-panel]')).not.toBeNull();
  }
});

it('keeps the translations when moving between steps', async () => {
  show(makeLesson(), '/?step=translate');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 1'), 'A company.');
  expect(screen.queryByText(/made an announcement/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Reveal reference for sentence 1' }));
  expect(screen.getByText(/made an announcement/)).toBeVisible();
  expect(screen.queryByText(/A train/)).not.toBeInTheDocument();

  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  await openColumn('Glossary and grammar');
  expect(screen.getByRole('tab', { name: /Glossary/ })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Next: Translate' }));
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('A company.');

  await openColumn('Your translations');
  await userEvent.click(screen.getByRole('button', { name: 'Reveal all references' }));
  expect(screen.getByText(/A train/)).toBeVisible();
});

it('switches the furigana in Read and in Translate on their own, off at first in Translate', async () => {
  show(makeLesson(), '/?step=read');
  const furigana = (step: string) =>
    within(screen.getByRole('region', { name: step })).getAllByText('かいしゃ')[0];
  expect(furigana('Read')).toBeVisible();

  await userEvent.click(screen.getByRole('switch', { name: 'Furigana' }));
  expect(furigana('Read')).not.toBeVisible();
  await userEvent.click(screen.getByRole('switch', { name: 'Furigana' }));
  expect(furigana('Read')).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  expect(furigana('Translate')).not.toBeVisible();
  await userEvent.click(screen.getByRole('switch', { name: 'Furigana' }));
  expect(furigana('Translate')).toBeVisible();
});

it('offers to make the audio only in Listen, and marks no sentence without any', async () => {
  const lesson = makeLesson({ sentences: makeSentences(false), voice_credit: null });
  const { container } = show(lesson, '/?step=read');
  expect(container.querySelector('p [aria-current]')).toBeNull();
  expect(screen.queryByRole('region', { name: 'Player' })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' }));
  expect(screen.getByRole('button', { name: 'Make audio' })).toBeVisible();
});

it('still has the translations after leaving the lesson, and only in that lesson', async () => {
  const { unmount } = show(makeLesson(), '/?step=translate');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 1'), 'A company.');
  await userEvent.click(screen.getByRole('button', { name: 'Reveal reference for sentence 1' }));
  unmount();

  const again = show(makeLesson(), '/?step=translate');
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('A company.');
  expect(screen.getByText(/made an announcement/)).toBeVisible();
  again.unmount();

  show(makeLesson({ id: 'run2' }), '/?step=translate');
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('');
});

it('offers to finish the audio when only some sentences have it', () => {
  const [first, ...rest] = makeSentences();
  if (!first) throw new Error('no sentences');
  show(makeLesson({ sentences: [first, ...rest.map((s) => ({ ...s, audio_url: null }))] }));
  expect(screen.getByText('Sentence 2 has no audio.')).toBeVisible();
  expect(screen.getByRole('button', { name: 'Make the missing audio' })).toBeVisible();
  expect(screen.getByRole('button', { name: 'Play' })).toBeVisible();
});

const DONE: Lesson['progress'] = { status: 'done', last_step: 'translate' };
const STARTED = { status: 'started', last_step: 'listen' };
const CORRECT: SentenceFeedback = {
  sentence: 1,
  translation: 'A company.',
  verdict: 'right',
  comment: 'Fine.',
};

it('reopens at the step it was left at, unless the address has one', () => {
  const lesson = makeLesson({ progress: { status: 'started', last_step: 'translate' } });
  const { unmount } = show(lesson);
  expect(screen.getByRole('region', { name: 'Translate' })).toBeVisible();
  unmount();
  show(lesson, '/?step=read');
  expect(screen.getByRole('region', { name: 'Read' })).toBeVisible();
});

it('is started by playing it, once, and by opening another step', async () => {
  const stored = accept('put', '/lessons/run1/progress', STARTED);
  show(makeLesson());
  expect(stored).toEqual([]);
  fireEvent.play(screen.getByTestId('audio'));
  await expect.poll(() => stored).toEqual([{ step: 'listen' }]);
  await userEvent.click(screen.getByRole('button', { name: 'Next: Read' }));
  fireEvent.play(screen.getByTestId('audio'));
  // A request sent by the second play would arrive before the one for this step.
  await userEvent.click(screen.getByRole('button', { name: 'Next: Translate' }));
  await expect.poll(() => stored).toContainEqual({ step: 'translate' });
  expect(stored).toEqual([{ step: 'listen' }, { step: 'read' }, { step: 'translate' }]);
});

it('is done only when the learner finishes it, without a rating', async () => {
  const stored: unknown[] = [];
  server.use(
    http.put<never, ProgressChange>('*/api/lessons/run1/progress', async ({ request }) => {
      const change = await request.json();
      stored.push(change);
      return HttpResponse.json({
        status: change.finished ? 'done' : 'started',
        last_step: change.step,
      });
    }),
  );
  show(makeLesson({ part: 1, parts_total: 3 }), '/?step=read');
  expect(screen.queryByRole('button', { name: 'Finish lesson' })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Next: Translate' }));
  await openColumn('Your translations');
  expect(screen.getByText(/continues this text with part 2 of 3/)).toBeVisible();
  expect(screen.queryByRole('radio')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Finish lesson' }));
  expect(await screen.findByRole('heading', { name: 'Lesson finished' })).toHaveFocus();
  expect(screen.getByText(/continues this text with part 2 of 3/)).toBeVisible();
  expect(screen.getByRole('group', { name: /How hard was it/ })).toBeVisible();
  expect(stored.at(-1)).toEqual({ step: 'translate', finished: true });
});

it('stores a rating and says what it is for', async () => {
  const rated = accept('post', '/lessons/run1/rating', { rating: 'too_hard' });
  accept('put', '/lessons/run1/progress', { status: 'done', last_step: 'read' });
  show(makeLesson({ progress: DONE }), '/?step=translate');
  await openColumn('Your translations');
  expect(screen.getByText(/development data/)).toHaveTextContent(
    'neither later lessons nor your level',
  );
  await userEvent.click(screen.getByRole('radio', { name: 'Too hard' }));
  await waitFor(() => expect(screen.getByRole('radio', { name: 'Too hard' })).toBeChecked());
  expect(rated).toEqual([{ rating: 'too_hard' }]);

  expect(screen.getByText('Saved. You can change it, but not clear it.')).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  expect(screen.getByRole('radio', { name: 'Too hard' })).toBeChecked();
});

it('leaves the arrow keys to the rating, not to the player', async () => {
  const rated = accept('post', '/lessons/run1/rating', { rating: 'right' });
  show(makeLesson({ rating: 'too_easy', progress: DONE }), '/?step=translate');
  await openColumn('Your translations');
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  screen.getByRole('radio', { name: 'Too easy' }).focus();
  await userEvent.keyboard('{ArrowRight}');
  await expect.poll(() => rated).toEqual([{ rating: 'right' }]);
  expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', 'Sentence 1 of 2');
});

it('asks for feedback on filled in sentences, without revealing the references', async () => {
  const asked = accept('post', '/lessons/run1/coach_feedback', [CORRECT]);
  show(makeLesson(), '/?step=translate');
  await openColumn('Your translations');
  expect(screen.getByRole('button', { name: 'Get feedback' })).toBeDisabled();
  const input = screen.getByLabelText('Your translation of sentence 1');
  await userEvent.type(input, 'A company.');
  await userEvent.click(screen.getByRole('button', { name: 'Get feedback' }));

  expect(await screen.findByText('Meaning correct.')).toBeVisible();
  expect(asked).toEqual([{ translations: [{ sentence: 1, translation: 'A company.' }] }]);
  expect(screen.queryByText(/made an announcement/)).not.toBeInTheDocument();
  // Nothing new to send, until the translation changes.
  expect(screen.getByRole('button', { name: 'All translations have feedback' })).toBeDisabled();
  await userEvent.type(input, ' No.');
  expect(screen.queryByText('Meaning correct.')).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Get feedback' })).toBeEnabled();
});

it.each<[CoachVerdict, string]>([
  ['right', 'Meaning correct.'],
  ['loose', 'Meaning correct, but loose.'],
  ['too_far', 'Too far from the sentence.'],
  ['wrong', 'Meaning changed.'],
])('says in words that a translation is %s', async (verdict, title) => {
  show(makeLesson({ feedback: [{ ...CORRECT, verdict }] }), '/?step=translate');
  await openColumn('Your translations');
  expect(screen.getByText(title)).toBeVisible();
});

it('shows stored feedback again, and why a request failed', async () => {
  const wrong: SentenceFeedback = { ...CORRECT, verdict: 'wrong', comment: '会社 is a company.' };
  accept('post', '/lessons/run1/coach_feedback', { detail: 'No feedback this time.' }, 503);
  show(makeLesson({ feedback: [wrong] }), '/?step=translate');
  await openColumn('Your translations');
  expect(screen.getByLabelText('Your translation of sentence 1')).toHaveValue('A company.');
  expect(screen.getByText('Meaning changed.')).toBeVisible();
  expect(screen.getByText(/会社 is a company/)).toBeVisible();

  await userEvent.type(screen.getByLabelText('Your translation of sentence 2'), 'Train.');
  await userEvent.click(screen.getByRole('button', { name: 'Get feedback' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No feedback this time.');
  expect(screen.getByLabelText('Your translation of sentence 2')).toHaveValue('Train.');

  const asked = accept('post', '/lessons/run1/coach_feedback', [wrong]);
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  await expect.poll(() => asked).toHaveLength(1);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('keeps playing when the step changes', async () => {
  show(makeLesson());
  const audio = screen.getByTestId('audio');
  await userEvent.click(screen.getByRole('button', { name: 'Play' }));
  await userEvent.click(screen.getByRole('button', { name: 'Next: Read' }));
  expect(screen.getByTestId('audio')).toBe(audio);
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' }));
  expect(screen.getByTestId('audio')).toBe(audio);
  expect(screen.getByRole('button', { name: 'Pause' })).toBeVisible();
});

it('keeps the player bar open or hidden when the step changes', async () => {
  show(makeLesson(), '/?step=read');
  await userEvent.click(screen.getByRole('button', { name: 'Show player' }));
  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  await userEvent.click(screen.getByRole('button', { name: 'Hide player' }));
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' }));
  expect(screen.getByRole('slider', { name: 'Position' })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(screen.queryByRole('slider')).not.toBeInTheDocument();
});

it('marks the current sentence in Read while the player is hidden', async () => {
  const { container } = show(makeLesson(), '/?step=read');
  const marked = () => container.querySelector('p [aria-current]')?.textContent;
  const first = marked();
  expect(first).toBeTruthy();
  await userEvent.keyboard('{ArrowRight}');
  expect(marked()).toBeTruthy();
  expect(marked()).not.toBe(first);
  expect(screen.getByRole('button', { name: 'Show player' })).toBeVisible();
});

it('keeps making the audio when the step changes', async () => {
  server.use(
    http.post('*/api/lessons/run1/audio', () => new Promise<HttpResponse<null>>(() => undefined)),
  );
  show(makeLesson({ sentences: makeSentences(false) }));
  await userEvent.click(screen.getByRole('button', { name: 'Make audio' }));
  await userEvent.click(screen.getByRole('button', { name: 'Go to Read' }));
  const read = screen.getByRole('region', { name: 'Read' });
  expect(read.contains(document.activeElement)).toBe(true);
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' }));
  expect(screen.getByRole('heading', { name: 'Making audio' })).toBeVisible();
});

it('moves the focus to the step that a Next button opens', async () => {
  show(makeLesson());
  screen.getByRole('button', { name: 'Next: Read' }).focus();
  await userEvent.keyboard('{Enter}');
  const read = screen.getByRole('region', { name: 'Read' });
  expect(read.contains(document.activeElement)).toBe(true);
  screen.getByRole('button', { name: 'Next: Translate' }).focus();
  await userEvent.keyboard('{Enter}');
  const translate = screen.getByRole('region', { name: 'Translate' });
  expect(translate.contains(document.activeElement)).toBe(true);
});

it('hides the glossary and grammar until asked, also after a visit to another step', async () => {
  show(makeLesson(), '/?step=read');
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
  await openColumn('Glossary and grammar');
  expect(screen.getByRole('tab', { name: /Glossary/ })).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(screen.getByRole('tab', { name: /Glossary/ })).toBeVisible();
  await openColumn('Glossary and grammar');
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
});

it('hides the glossary and grammar with the button in the column, and turns the switch off', async () => {
  show(makeLesson(), '/?step=read');
  await openColumn('Glossary and grammar');
  await userEvent.click(screen.getByRole('button', { name: 'Hide glossary and grammar' }));
  expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
  const notes = screen.getByRole('switch', { name: 'Glossary and grammar' });
  expect(notes).not.toBeChecked();
  expect(notes).toHaveFocus();
});

it('hides references again, one or all', async () => {
  show(makeLesson(), '/?step=translate');
  await openColumn('Your translations');
  const hideAll = screen.getByRole('button', { name: 'Hide all references' });
  expect(hideAll).toBeDisabled();
  await userEvent.click(screen.getByRole('button', { name: 'Reveal all references' }));
  expect(screen.getByRole('button', { name: 'Reveal all references' })).toBeDisabled();

  await userEvent.click(screen.getByRole('button', { name: 'Hide reference for sentence 1' }));
  expect(screen.getByRole('button', { name: 'Reveal reference for sentence 1' })).toHaveFocus();
  expect(screen.queryByText(/made an announcement/)).not.toBeInTheDocument();
  expect(screen.getByText(/A train/)).toBeVisible();
  await userEvent.click(hideAll);
  expect(screen.queryByText(/A train/)).not.toBeInTheDocument();
});

it('counts the translated sentences, without spaces as one', async () => {
  show(makeLesson({ progress: DONE }), '/?step=translate');
  await openColumn('Your translations');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 1'), 'A company.');
  await userEvent.type(screen.getByLabelText('Your translation of sentence 2'), '  ');
  expect(screen.getByText('1 of 2 sentences translated')).toBeVisible();
  expect(screen.getByText(/You translated 1 of 2 sentences/)).toBeVisible();
});

it('hides the side column of Translate with its button, and shows it with the switch', async () => {
  show(makeLesson(), '/?step=translate');
  const column = () => screen.queryByRole('complementary', { name: 'Your translations' });
  expect(column()).not.toBeInTheDocument();
  await openColumn('Your translations');
  expect(column()).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: 'Hide your translations' }));
  expect(column()).not.toBeInTheDocument();
  const toggle = screen.getByRole('switch', { name: 'Your translations' });
  expect(toggle).not.toBeChecked();
  expect(toggle).toHaveFocus();
  await userEvent.click(toggle);
  expect(column()).toBeVisible();
});

it('shows the lesson details on request, keeping the steps and the audio', async () => {
  show(makeLesson());
  const audio = screen.getByTestId('audio');
  expect(screen.queryByText(/Originally published/)).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Show lesson details' })).toHaveAttribute(
    'aria-expanded',
    'false',
  );
  expect(screen.getByText('Published 12 March 2011')).toBeVisible();
  expect(screen.getByRole('heading', { level: 1, name: '新しい電車' })).toBeVisible();

  await userEvent.click(screen.getByRole('button', { name: 'Show lesson details' }));
  expect(screen.getByText(/Originally published/)).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(screen.getByText(/Originally published/)).toBeVisible();
  expect(screen.getByTestId('audio')).toBe(audio);
  await userEvent.click(screen.getByRole('button', { name: 'Hide lesson details' }));
  expect(screen.queryByText(/Originally published/)).not.toBeInTheDocument();
});

const grammarSwitch = () => screen.queryByRole('switch', { name: 'Highlight grammar' });
const marked = (container: HTMLElement) => {
  return [...container.querySelectorAll(`.${readStyles.grammar}`)].map((mark) => mark.textContent);
};

it('marks the grammar in Read at first, until it is switched off', async () => {
  const { container } = show(makeLesson(), '/?step=read');
  expect(grammarSwitch()).toBeChecked();
  expect(marked(container)).toEqual([expect.stringMatching(/^会社.*が$/)]);

  await userEvent.click(screen.getByRole('switch', { name: 'Highlight grammar' }));
  expect(marked(container)).toEqual([]);
  await userEvent.click(screen.getByRole('button', { name: '3. Translate' }));
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(grammarSwitch()).not.toBeChecked();
});

it('has no grammar switch without notes', () => {
  show(makeLesson({ grammar_notes: [] }), '/?step=read');
  expect(grammarSwitch()).not.toBeInTheDocument();
});

const summary = () => screen.getByText('〜が', { selector: 'summary *' }).closest('summary');

it('opens the grammar note from the card of a marked word', async () => {
  show(makeLesson(), '/?step=read');
  await userEvent.click(screen.getByRole('button', { name: /^会社/ }));
  await userEvent.click(screen.getByRole('button', { name: 'Grammar: 〜が' }));
  expect(screen.getByRole('tab', { name: /Grammar/ })).toHaveAttribute('aria-selected', 'true');
  expect(screen.getByText(/Marks the subject/)).toBeVisible();
  expect(summary()).toHaveFocus();
  expect(screen.queryByRole('button', { name: 'Grammar: 〜が' })).not.toBeInTheDocument();
});

it('shows the level of a grammar note, if it has one', async () => {
  const notes = makeLesson().grammar_notes;
  const withoutLevel = notes.map((note) => ({ ...note, pattern: '〜を', level: null }));
  show(makeLesson({ grammar_notes: [...notes, ...withoutLevel] }), '/?step=read');
  await openColumn('Glossary and grammar');
  await userEvent.click(screen.getByRole('tab', { name: /Grammar/ }));
  expect(screen.getAllByText(/^about N/).map((chip) => chip.textContent)).toContain('about N5');
  expect(screen.getByText('〜を').closest('summary')).not.toHaveTextContent('about');
});

it('opens the grammar note by keyboard, also with the marks off', async () => {
  show(makeLesson(), '/?step=read');
  await userEvent.click(screen.getByRole('switch', { name: 'Highlight grammar' }));
  screen.getByRole('button', { name: /^会社/ }).focus();
  await userEvent.keyboard('{Enter}');
  while (document.activeElement?.textContent !== 'Grammar: 〜が') await userEvent.tab();
  await userEvent.keyboard('{Enter}');
  expect(screen.getByText(/Marks the subject/)).toBeVisible();
  expect(summary()).toHaveFocus();
});

const openNoteFromCard = async () => {
  await userEvent.click(screen.getByRole('button', { name: /^会社/ }));
  await userEvent.click(screen.getByRole('button', { name: 'Grammar: 〜が' }));
};

it('opens the same grammar note again', async () => {
  show(makeLesson(), '/?step=read');
  await openNoteFromCard();
  await userEvent.click(screen.getByText('〜が', { selector: 'summary *' }));
  expect(summary()?.parentElement).not.toHaveAttribute('open');

  await openNoteFromCard();
  expect(summary()?.parentElement).toHaveAttribute('open');
  expect(summary()).toHaveFocus();
});

it.each([
  ['the column is closed', ['Hide glossary and grammar', 'Glossary and grammar']],
  ['the tab is changed', [/^Glossary \d/, /^Grammar \d/]],
])('forgets the asked note when %s', async (_, names) => {
  show(makeLesson(), '/?step=read');
  await openNoteFromCard();
  for (const name of names) {
    const role = screen.queryByRole('tab', { name })
      ? 'tab'
      : screen.queryByRole('switch', { name })
        ? 'switch'
        : 'button';
    await userEvent.click(screen.getByRole(role, { name }));
  }
  expect(summary()?.parentElement).not.toHaveAttribute('open');
  expect(summary()).not.toHaveFocus();
});

it('has no grammar line in the card of another word', async () => {
  show(makeLesson(), '/?step=read');
  await userEvent.click(screen.getByRole('button', { name: /^発表/ }));
  expect(screen.getByRole('status')).toHaveTextContent('announcement');
  expect(screen.queryByRole('button', { name: /Grammar:/ })).not.toBeInTheDocument();
});

/** The API of the known grammar, for the one note 〜が. */
const knownGrammarApi = (ids: number[]) => {
  const added: unknown[] = [];
  server.use(
    http.get('*/api/lessons/:id/known_grammar', () =>
      HttpResponse.json(ids.length > 0 ? [{ pattern: '〜が', known_ids: ids }] : []),
    ),
    http.post('*/api/known_grammar', async ({ request }) => {
      added.push(await request.json());
      ids.push(7);
      return HttpResponse.json(makeKnownGrammar({ id: 7, pattern: '〜が' }), { status: 201 });
    }),
    http.delete('*/api/known_grammar/:id', ({ params }) => {
      ids.splice(ids.indexOf(Number(params.id)), 1);
      return new HttpResponse(null, { status: 204 });
    }),
  );
  return added;
};

it('marks a grammar note as known and undoes it, by keyboard', async () => {
  const added = knownGrammarApi([]);
  const { container } = show(makeLesson(), '/?step=read');
  await openNoteFromCard();
  const before = marked(container);
  const know = screen.getByRole('button', { name: 'I know this: 〜が' });
  await waitFor(() => expect(know).toBeEnabled());
  while (document.activeElement !== know) await userEvent.tab();
  await userEvent.keyboard('{Enter}');

  await waitFor(() => expect(know).toHaveAccessibleName('Known: 〜が'));
  expect(know).toHaveFocus();
  expect(added).toEqual([{ lesson_id: 'run1', pattern: '〜が' }]);
  expect(summary()).toHaveTextContent('Known');
  expect(marked(container)).toEqual(before); // still marked in the text

  await userEvent.keyboard('{Enter}');
  await waitFor(() => expect(know).toHaveAccessibleName('I know this: 〜が'));
  expect(summary()).not.toHaveTextContent('Known');
});

it('undoes every known pattern that matches the note', async () => {
  const ids = [3, 4];
  knownGrammarApi(ids);
  show(makeLesson(), '/?step=read');
  await openNoteFromCard();
  await userEvent.click(await screen.findByRole('button', { name: 'Known: 〜が' }));
  expect(await screen.findByRole('button', { name: 'I know this: 〜が' })).toBeVisible();
  expect(ids).toEqual([]);
});

it('says why a grammar note could not be marked as known', async () => {
  server.use(
    http.post('*/api/known_grammar', () =>
      HttpResponse.json({ detail: 'The database is locked.' }, { status: 500 }),
    ),
  );
  show(makeLesson(), '/?step=read');
  await openNoteFromCard();
  const know = screen.getByRole('button', { name: 'I know this: 〜が' });
  await waitFor(() => expect(know).toBeEnabled());
  await userEvent.click(know);
  expect(await screen.findByRole('alert')).toHaveTextContent('The database is locked.');
  expect(know).toHaveAccessibleName('I know this: 〜が');
});
