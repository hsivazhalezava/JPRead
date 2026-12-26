import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { TextLesson } from '../../api/types';
import {
  accept,
  answer,
  makeLesson,
  makeSentences,
  makeWord,
  server,
  token,
} from '../../test/helpers';
import { ReadStep } from './ReadStep';
import styles from './ReadStep.module.css';

const show = (changes: Partial<TextLesson> = {}, current: number | null = 0, furigana = true) => {
  return render(
    <ReadStep
      frame={{ end: null, focusOnOpen: false, openStep: vi.fn() }}
      lesson={makeLesson(changes)}
      current={current}
      furigana={furigana}
      onFuriganaChange={vi.fn()}
      showGrammar
      onShowGrammarChange={vi.fn()}
      notes
      onNotesChange={vi.fn()}
    />,
  );
};

// A word in the text, not its Save button.
const word = (text: string) => {
  return screen.getByRole('button', { name: (name) => name.includes(text) && !name.includes(':') });
};

it('marks the current sentence', () => {
  const { container } = show();
  expect(container.querySelector('[aria-current]')).toHaveTextContent('会社');
});

it('shows the glossary meaning on hover, and only while hovering', async () => {
  show();
  await userEvent.hover(word('発表'));
  expect(screen.getByRole('status')).toHaveTextContent('announcement');
  expect(screen.getByRole('status')).toHaveTextContent('about N3');
  await userEvent.unhover(word('発表'));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});

it('keeps a clicked card open until Escape, with the meaning from the dictionary', async () => {
  answer('/meanings', {
    word: '会社',
    reading: 'かいしゃ',
    meaning: 'company',
    meaning_source: 'jmdict',
  });
  show();
  await userEvent.click(word('会社'));
  await userEvent.unhover(word('会社'));
  expect(await screen.findByText('company')).toBeVisible();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByText('company')).not.toBeInTheDocument();
});

it('opens a card from the keyboard and does not offer punctuation', async () => {
  show();
  word('発表').focus();
  await userEvent.keyboard('{Enter}');
  expect(screen.getByRole('status')).toHaveTextContent('announcement');
  expect(screen.queryByRole('button', { name: '。' })).not.toBeInTheDocument();
});

it('shows the card while the focus is on the word or in the card', async () => {
  show();
  await userEvent.tab(); // Furigana
  await userEvent.tab(); // Original text
  await userEvent.tab(); // Grammar
  await userEvent.tab(); // Glossary and grammar
  await userEvent.tab();
  expect(word('会社')).toHaveFocus();
  expect(screen.getByRole('status')).toHaveTextContent('かいしゃ');
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  expect(word('会社')).toHaveFocus();
});

it('closes a kept card with its button and gives the focus back to the word', async () => {
  show();
  await userEvent.hover(word('発表'));
  expect(screen.queryByRole('button', { name: 'Close' })).not.toBeInTheDocument();
  await userEvent.click(word('発表'));
  await userEvent.click(screen.getByRole('button', { name: 'Close' }));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  expect(word('発表')).toHaveFocus();
});

const originalSwitch = () => screen.getByRole('switch', { name: 'Original text beside it' });

it('shows the original text at every level', async () => {
  show({ target_level: 'N4' });
  expect(screen.queryByText('元の記事。')).not.toBeInTheDocument();
  await userEvent.click(originalSwitch());
  expect(screen.getByText('元の記事。')).toBeVisible();
  expect(screen.getByText('Original, Wikinews')).toBeVisible();
});

it('puts paragraphs side by side only if both texts have the same number', async () => {
  const text = '会社が発表。\n\n電車。';
  const rowOf = (original: string) => screen.getByText(original).parentElement?.parentElement;
  const { unmount } = show({ text, source_text: '元の一。\n\n元の二。' });
  await userEvent.click(originalSwitch());
  expect(rowOf('元の一。')).toHaveTextContent('会社');
  expect(rowOf('元の一。')).not.toHaveTextContent('電車');
  expect(rowOf('元の二。')).toHaveTextContent('電車');
  unmount();

  show({ text, source_text: '元の一。\n\n元の二。\n\n元の三。' });
  await userEvent.click(originalSwitch());
  expect(rowOf('元の一。')).toBe(rowOf('元の三。'));
});

it('says why there is no original text to show', () => {
  const { unmount } = show({ source_text: '' });
  expect(originalSwitch()).toBeDisabled();
  expect(originalSwitch()).toHaveAccessibleDescription(/isn't available/);
  unmount();
  show({ source_text: makeLesson().text });
  expect(originalSwitch()).toHaveAccessibleDescription(/uses the original text as it is/);
});

it('has the glossary and the grammar notes in tabs', async () => {
  show();
  expect(screen.getByRole('tabpanel', { name: /Glossary/ })).toHaveTextContent('announcement');
  expect(screen.queryByText('〜が')).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('tab', { name: /Grammar/ }));
  const notes = screen.getByRole('tabpanel', { name: /Grammar/ });
  expect(notes).not.toHaveTextContent('announcement');
  expect(screen.getByText(/Marks the subject/)).not.toBeVisible();
  await userEvent.click(screen.getByText('〜が'));
  expect(screen.getByText(/Marks the subject/)).toBeVisible();
});

it('says so when a lesson has no glossary or grammar notes', async () => {
  show({ glossary: [], grammar_notes: [] });
  expect(screen.getByText('This lesson has no glossary.')).toBeVisible();
  await userEvent.click(screen.getByRole('tab', { name: /Grammar/ }));
  expect(screen.getByText('This lesson has no grammar notes.')).toBeVisible();
});

it('closes a kept card on a click outside, not on one inside', async () => {
  show();
  await userEvent.click(word('発表'));
  await userEvent.click(screen.getByText('announcement', { selector: '[role=status] *' }));
  expect(screen.getByRole('status')).toBeVisible();
  await userEvent.click(screen.getByRole('tab', { name: /Grammar/ }));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});

it('saves a word from its card and removes it from the glossary', async () => {
  const saved = accept('post', '/words', makeWord({ id: 7 }), 201);
  const removed: string[] = [];
  server.use(
    http.delete('*/api/words/:id', ({ params }) => {
      removed.push(String(params.id));
      return new HttpResponse(null, { status: 204 });
    }),
  );
  show();
  await userEvent.click(word('発表'));
  const inCard = within(screen.getByRole('status'));
  const save = inCard.getByRole('button', { name: 'Save word: 発表' });
  await expect.poll(() => save.hasAttribute('disabled')).toBe(false);
  await userEvent.click(save);
  expect(await inCard.findByRole('button', { name: 'Saved: 発表' })).toBeVisible();
  expect(saved).toEqual([{ lesson_id: 'run1', word: '発表', reading: 'はっぴょう' }]);

  const inGlossary = within(screen.getByRole('tabpanel'));
  await userEvent.click(inGlossary.getByRole('button', { name: 'Saved: 発表' }));
  expect(await inGlossary.findByRole('button', { name: 'Save word: 発表' })).toBeVisible();
  expect(removed).toEqual(['7']);
});

it('shows a katakana word as saved when the text has its reading in hiragana', async () => {
  answer('/words', [makeWord({ word: 'ユーロ', reading: 'ユーロ' })]);
  const euro = { ...token('ユーロ', null, null), reading: 'ゆーろ' };
  show({
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, tokens: [euro] } : s)),
    glossary: [],
  });
  await userEvent.click(word('ユーロ'));
  expect(await screen.findByRole('button', { name: 'Saved: ユーロ' })).toBeVisible();
});

it('says why a word could not be saved', async () => {
  accept('post', '/words', { detail: 'The lesson does not have the word.' }, 422);
  show();
  const save = within(screen.getByRole('tabpanel')).getByRole('button', {
    name: 'Save word: 発表',
  });
  await expect.poll(() => save.hasAttribute('disabled')).toBe(false);
  await userEvent.click(save);
  expect(await screen.findByRole('alert')).toHaveTextContent('does not have the word');
});

it('flags a doubtful reading after the sentence, and explains it on hover or click', async () => {
  const { container } = show({}, 1);
  const flag = screen.getByRole('button', { name: 'Check reading' });
  expect(container.querySelector('[aria-current]')).toHaveTextContent('電車');
  expect(container.querySelector('[aria-current]')).not.toContainElement(flag);
  expect(screen.queryByText(/The voice may read/)).not.toBeInTheDocument();

  await userEvent.hover(flag);
  expect(screen.getByRole('status')).toHaveTextContent(/The voice may read a word/);
  await userEvent.unhover(flag);
  expect(screen.queryByRole('status')).not.toBeInTheDocument();

  await userEvent.click(flag);
  await userEvent.unhover(flag);
  expect(screen.getByRole('status')).toBeVisible();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});

const isLarge = () => screen.getByRole('status').querySelector('[data-large-card]') !== null;

it('has a larger card for a word with a grammar note or a long meaning', async () => {
  const glossary = makeLesson().glossary.map((item) => ({
    ...item,
    meaning: 'a long meaning, '.repeat(8),
  }));
  const { unmount } = show();
  await userEvent.hover(word('発表'));
  expect(isLarge()).toBe(false);
  await userEvent.unhover(word('発表'));
  await userEvent.hover(word('会社'));
  expect(isLarge()).toBe(true);
  unmount();

  show({ glossary });
  await userEvent.hover(word('発表'));
  expect(isLarge()).toBe(true);
});

const openGrammar = async () => {
  await userEvent.click(screen.getByRole('tab', { name: /Grammar/ }));
  const [details] = screen.getByRole('tabpanel').getElementsByTagName('details');
  await userEvent.click(screen.getByText('〜が'));
  return details;
};
const marks = (element?: HTMLElement) => {
  return [...(element?.querySelectorAll(`.${String(styles.grammar)}`) ?? [])].map((mark) =>
    // Without the furigana.
    [...mark.querySelectorAll('rt')].reduce(
      (text, rt) => text.replace(rt.textContent, ''),
      mark.textContent,
    ),
  );
};

it('shows the clause of a note and its examples, with the pattern marked', async () => {
  const [note] = makeLesson().grammar_notes;
  const [sentence] = makeSentences();
  const example = {
    ja: '電車が。',
    phrase: '電車が',
    en: 'The train.',
    tokens: [
      ...(makeSentences()[1]?.tokens.slice(0, 1) ?? []),
      ...(sentence?.tokens.slice(1, 2) ?? []),
    ],
  };
  show({ grammar_notes: note ? [{ ...note, examples: [example] }] : [] });
  const details = await openGrammar();
  expect(marks(details)).toEqual(['会社が', '電車が']);
  const examples = within(screen.getByRole('list', { name: 'Examples' }));
  expect(examples.getByText('The train.')).toBeVisible();
  expect(examples.getByText('でんしゃ')).toBeVisible();
  expect(screen.getByText('The examples are written by a model.')).toBeVisible();
});

it('says nothing about examples in a lesson without any', async () => {
  show();
  const details = await openGrammar();
  expect(marks(details)).toEqual(['会社が']);
  expect(screen.queryByText(/written by a model/)).not.toBeInTheDocument();
  expect(screen.queryByRole('list', { name: 'Examples' })).not.toBeInTheDocument();
});

it('hides the furigana of the notes with that of the text', async () => {
  show({}, 0, false);
  const details = await openGrammar();
  expect(details?.querySelector('rt')).not.toBeVisible();
});
