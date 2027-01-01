import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import type { TextLesson, Token } from '../../api/types';
import {
  accept,
  answer,
  makeKnownWord,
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
      frame={{ next: null, footer: null, focusOnOpen: false }}
      lesson={makeLesson(changes)}
      current={current}
      furigana={furigana}
      onFuriganaChange={vi.fn()}
      highlightGrammar
      onHighlightGrammarChange={vi.fn()}
      isGlossaryOpen
      onGlossaryOpenChange={vi.fn()}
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
  expect(screen.getByRole('status')).toHaveTextContent('about N2');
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
  await userEvent.tab(); // Highlight grammar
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

it('says why there is no original text to compare with', () => {
  show({ source_text: makeLesson().text });
  expect(originalSwitch()).toBeDisabled();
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

it('marks a word as known and undoes it by keyboard, on the card and in the glossary', async () => {
  const known = accept('post', '/known_words', makeKnownWord({ id: 5 }), 201);
  const removed: string[] = [];
  server.use(
    http.delete('*/api/known_words/:id', ({ params }) => {
      removed.push(String(params.id));
      return new HttpResponse(null, { status: 204 });
    }),
  );
  show();
  word('発表').focus();
  await userEvent.keyboard('{Enter}');
  const inCard = within(screen.getByRole('status'));
  await expect.poll(() => inCard.getByRole('button', { name: /I know this/ })).toBeEnabled();
  await userEvent.tab(); // Close
  await userEvent.tab(); // Save word
  await userEvent.tab();
  await userEvent.keyboard('{Enter}');
  const added = await inCard.findByRole('button', { name: 'Known: 発表' });
  expect(added).toHaveFocus();
  expect(known).toEqual([{ lesson_id: 'run1', word: '発表', reading: 'はっぴょう' }]);
  expect(inCard.getByRole('button', { name: 'Save word: 発表' })).toBeVisible();

  const inGlossary = within(screen.getByRole('tabpanel'));
  inGlossary.getByRole('button', { name: 'Known: 発表' }).focus();
  await userEvent.keyboard('{Enter}');
  expect(await inGlossary.findByRole('button', { name: 'I know this: 発表' })).toHaveFocus();
  expect(removed).toEqual(['5']);
});

it('offers "I know this" only for words that count as hard', async () => {
  const tokens = [
    token('逆転', 'ぎゃくてん', 'N1'),
    token('会社', 'かいしゃ', 'N5'),
    token('保持', 'ほじ', 'N3'),
    { ...token('競泳', 'きょうえい', null), is_content_word: true },
    token('東京', 'とうきょう', null),
  ];
  answer('/meanings', { word: '', reading: '', meaning: null, meaning_source: null });
  show({
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, tokens } : s)),
    glossary: [],
    grammar_notes: [],
  });
  const offered = async (text: string) => {
    await userEvent.click(word(text));
    const card = within(screen.getByRole('status'));
    expect(card.getByRole('button', { name: `Save word: ${text}` })).toBeVisible();
    return card.queryByRole('button', { name: `I know this: ${text}` }) !== null;
  };
  expect(await offered('逆転')).toBe(true);
  expect(await offered('会社')).toBe(false);
  expect(await offered('保持')).toBe(false); // the level of the lesson
  expect(await offered('競泳')).toBe(true);
  expect(screen.getByRole('status')).toHaveTextContent('not in the word list');
  expect(await offered('東京')).toBe(false);
  expect(screen.getByRole('status')).not.toHaveTextContent('word list');
});

it('shows the part of speech after the reading', async () => {
  const tokens = [{ ...token('逆転', 'ぎゃくてん', 'N1'), part_of_speech: 'noun' }];
  answer('/meanings', { word: '', reading: '', meaning: null, meaning_source: null });
  show({
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, tokens } : s)),
    glossary: [],
    grammar_notes: [],
  });
  await userEvent.click(word('逆転'));
  expect(screen.getByRole('status')).toHaveTextContent('ぎゃくてん · noun');
});

it.each(['particle', 'auxiliary', 'copula'])(
  'shows no reading, level or word buttons for a %s, but its grammar note',
  async (partOfSpeech) => {
    // A level and another reading, so that their absence shows.
    const tokens = [{ ...token('よう', 'ヨウ', 'N4'), part_of_speech: partOfSpeech }];
    const note = {
      sentence: 1,
      phrase: 'よう',
      pattern: '〜ようだ',
      explanation: 'It seems.',
      level: 'N4',
      examples: [],
    };
    answer('/meanings', {
      word: 'よう',
      reading: 'ヨウ',
      meaning: 'like',
      meaning_source: 'jmdict',
    });
    show({
      sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, ja: 'よう', tokens } : s)),
      glossary: [],
      grammar_notes: [note],
    });
    await userEvent.click(word('よう'));
    const card = within(screen.getByRole('status'));
    expect(await card.findByText('like')).toBeVisible();
    expect(screen.getByRole('status')).toHaveTextContent(partOfSpeech);
    expect(screen.getByRole('status')).not.toHaveTextContent('ヨウ');
    expect(screen.getByRole('status')).not.toHaveTextContent('JLPT');
    expect(
      card.queryByRole('button', { name: /^(Save word|I know this)/ }),
    ).not.toBeInTheDocument();
    expect(card.getByRole('button', { name: 'Grammar: 〜ようだ' })).toBeVisible();
  },
);

it('offers "I know this" at N1 only for words without a level', async () => {
  const item = { meaning: 'x', meaning_source: 'llm' } as const;
  const tokens = [
    token('逆転', 'ぎゃくてん', 'N1'),
    { ...token('競泳', 'きょうえい', null), is_content_word: true },
  ];
  show({
    target_level: 'N1',
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, tokens } : s)),
    glossary: [
      { ...item, word: '逆転', reading: 'ぎゃくてん', level: 'N1' },
      { ...item, word: '競泳', reading: 'きょうえい', level: null },
    ],
  });
  const known = (panel: HTMLElement) =>
    within(panel)
      .queryAllByRole('button', { name: /^I know this/ })
      .map((button) => button.getAttribute('aria-label'));
  expect(known(screen.getByRole('tabpanel'))).toEqual(['I know this: 競泳']);
  await userEvent.click(word('逆転'));
  expect(known(screen.getByRole('status'))).toEqual([]);
  await userEvent.click(word('競泳'));
  expect(known(screen.getByRole('status'))).toEqual(['I know this: 競泳']);
});

it('takes a word with another reading than the glossary has for another word', async () => {
  answer('/meanings', { word: '金', reading: 'かね', meaning: 'money', meaning_source: 'jmdict' });
  const known = accept('post', '/known_words', makeKnownWord({ word: '金', reading: 'かね' }), 201);
  const gold = {
    word: '金',
    reading: 'きん',
    level: null,
    meaning: 'gold',
    meaning_source: 'llm',
  } as const;
  const tokens = [{ ...token('金', 'かね', null), is_content_word: true }];
  show({
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, tokens } : s)),
    glossary: [gold],
  });
  await userEvent.click(word('金'));
  const card = within(screen.getByRole('status'));
  expect(await card.findByText('money')).toBeVisible();
  expect(card.queryByText('gold')).not.toBeInTheDocument();
  await expect.poll(() => card.getByRole('button', { name: /I know this/ })).toBeEnabled();
  await userEvent.click(card.getByRole('button', { name: /I know this/ }));
  expect(await card.findByRole('button', { name: 'Known: 金' })).toBeVisible();
  expect(known).toEqual([{ lesson_id: 'run1', word: '金', reading: 'かね' }]);
  const glossary = within(screen.getByRole('tabpanel'));
  expect(glossary.getByRole('button', { name: 'I know this: 金' })).toBeVisible();
});

it('names a word that could not be marked, and tries again', async () => {
  accept('post', '/known_words', { detail: 'database is locked' }, 500);
  show();
  const know = within(screen.getByRole('tabpanel')).getByRole('button', {
    name: 'I know this: 発表',
  });
  await expect.poll(() => know).toBeEnabled();
  await userEvent.click(know);
  const popup = await screen.findByRole('alert');
  expect(popup).toHaveTextContent("Couldn't mark 発表 as known.");
  expect(popup).toHaveTextContent('database is locked');
  await userEvent.click(within(popup).getByRole('button', { name: 'Close' }));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();

  await userEvent.click(know);
  accept('post', '/known_words', makeKnownWord(), 201);
  await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('button', { name: 'Known: 発表' })).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it.each([
  {
    path: '/words',
    entry: makeWord({ id: 7 }),
    on: 'Saved: 発表',
    off: 'Save word: 発表',
    message: "Couldn't remove 発表 from the saved words.",
  },
  {
    path: '/known_words',
    entry: makeKnownWord({ id: 7 }),
    on: 'Known: 発表',
    off: 'I know this: 発表',
    message: "Couldn't remove 発表 from the known words.",
  },
])('keeps a word that could not be removed from $path, and tries again', async (list) => {
  answer(list.path, [list.entry]);
  const asked: string[] = [];
  const answerDelete = (status: number) =>
    server.use(
      http.delete(`*/api${list.path}/:id`, ({ params }) => {
        asked.push(String(params.id));
        return status === 204
          ? new HttpResponse(null, { status })
          : HttpResponse.json({ detail: 'database is locked' }, { status });
      }),
    );
  answerDelete(500);
  show();
  const glossary = within(screen.getByRole('tabpanel'));
  await userEvent.click(await glossary.findByRole('button', { name: list.on }));
  expect(await screen.findByRole('alert')).toHaveTextContent(list.message);
  expect(glossary.getByRole('button', { name: list.on })).toBeVisible();

  answerDelete(204);
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await glossary.findByRole('button', { name: list.off })).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(asked).toEqual(['7', '7']);
});

it('gives the focus back when the popup of a failed word closes', async () => {
  accept('post', '/known_words', { detail: 'database is locked' }, 500);
  show();
  word('発表').focus();
  await userEvent.keyboard('{Enter}');
  const card = within(screen.getByRole('status'));
  const know = card.getByRole('button', { name: 'I know this: 発表' });
  await expect.poll(() => know).toBeEnabled();
  const press = async (name: string) => {
    (await screen.findByRole('button', { name })).focus();
    await userEvent.keyboard('{Enter}');
  };
  know.focus();
  await userEvent.keyboard('{Enter}');
  await press('Try again');
  expect(know).toHaveFocus();

  const popup = within(await screen.findByRole('alert'));
  await userEvent.click(screen.getByRole('tab', { name: /Glossary/ })); // closes the card
  expect(know).not.toBeInTheDocument();
  popup.getByRole('button', { name: 'Close' }).focus();
  await userEvent.keyboard('{Enter}');
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(document.activeElement).toHaveAttribute('data-step-panel');
});

it('does not take another known word until the first one is stored', async () => {
  const stored: unknown[] = [];
  let finish = () => {};
  const wait = new Promise<void>((resolve) => {
    finish = resolve;
  });
  server.use(
    http.post('*/api/known_words', async ({ request }) => {
      stored.push(await request.json());
      await wait;
      return HttpResponse.json(makeKnownWord(), { status: 201 });
    }),
  );
  const items = makeLesson().glossary;
  const others = items.map((item) => ({ ...item, word: '逆転', reading: 'ぎゃくてん' }));
  show({ glossary: [...items, ...others] });
  const glossary = within(screen.getByRole('tabpanel'));
  const first = glossary.getByRole('button', { name: 'I know this: 発表' });
  const second = glossary.getByRole('button', { name: 'I know this: 逆転' });
  await expect.poll(() => first).toBeEnabled();
  await userEvent.click(first);
  expect(second).toHaveAttribute('aria-disabled', 'true');
  expect(glossary.getByRole('button', { name: 'Save word: 逆転' })).not.toHaveAttribute(
    'aria-disabled',
  );
  await userEvent.click(second);
  finish();
  expect(await glossary.findByRole('button', { name: 'Known: 発表' })).toBeVisible();
  await expect.poll(() => second.hasAttribute('aria-disabled')).toBe(false);
  expect(stored).toHaveLength(1);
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
  const flag = screen.getByRole('button', { name: /^Sentence 2: the voice may differ/ });
  expect(container.querySelector('[aria-current]')).toHaveTextContent('電車');
  expect(container.querySelector('[aria-current]')).not.toContainElement(flag);
  expect(screen.queryByText(/the voice may read/)).not.toBeInTheDocument();

  await userEvent.hover(flag);
  expect(screen.getByRole('status')).toHaveTextContent(
    'In sentence 2, the voice may read a word differently from the furigana.',
  );
  await userEvent.unhover(flag);
  expect(screen.queryByRole('status')).not.toBeInTheDocument();

  await userEvent.click(flag);
  await userEvent.unhover(flag);
  expect(screen.getByRole('status')).toBeVisible();
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('status')).not.toBeInTheDocument();

  await userEvent.click(flag);
  await userEvent.click(screen.getByRole('button', { name: 'Close' }));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  expect(flag).toHaveFocus();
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

/** A sentence whose first word is made of the given tokens. */
const showWord = (tokens: Token[], changes: Partial<TextLesson> = {}) => {
  const ja = tokens.map(({ surface }) => surface).join('');
  show({
    sentences: makeSentences().map((s) => (s.index === 1 ? { ...s, ja, tokens } : s)),
    glossary: [],
    grammar_notes: [],
    ...changes,
  });
};

const tsukurareta = [
  {
    ...token('作ら', null, 'N2'),
    dictionary_form: '作る',
    reading: 'つくる',
    part_of_speech: 'verb',
    forms: ['passive', 'past'],
    endings: 2,
    ruby: [
      { text: '作', reading: 'つく' },
      { text: 'ら', reading: null },
    ],
  },
  token('れ', null, null),
  token('た', null, null),
];
const make = { word: '作る', reading: 'つくる', meaning: 'to make', meaning_source: 'jmdict' };

it('has one card for a word with its endings, with the buttons of its dictionary form', async () => {
  answer('/meanings', make);
  const saved = accept('post', '/words', makeWord({ id: 7, word: '作る' }), 201);
  showWord(tsukurareta);
  expect(screen.queryByRole('button', { name: 'た' })).not.toBeInTheDocument();

  await userEvent.click(word('られた'));
  const card = within(screen.getByRole('status'));
  expect(screen.getByRole('status')).toHaveTextContent('作るつくる · verb');
  expect(screen.getByRole('status')).not.toHaveTextContent('つくられた');
  expect(await card.findByText('to make')).toBeVisible();
  expect(screen.getByRole('status')).toHaveTextContent(
    '作られたpassive, pastpassive: is done by someone',
  );
  expect(screen.getByRole('status')).toHaveTextContent('about N2');
  expect(card.getByRole('button', { name: 'I know this: 作る' })).toBeVisible();
  const save = card.getByRole('button', { name: 'Save word: 作る' });
  await expect.poll(() => save.hasAttribute('disabled')).toBe(false);
  await userEvent.click(save);
  expect(saved).toEqual([{ lesson_id: 'run1', word: '作る', reading: 'つくる' }]);
});

it('opens the note of a phrase that begins inside a word', async () => {
  answer('/meanings', make);
  const grammar_notes = makeLesson().grammar_notes.map((note) => ({
    ...note,
    sentence: 1,
    phrase: 'れた',
    pattern: '〜れる',
  }));
  showWord(tsukurareta, { grammar_notes });
  expect(word('られた').closest(`.${styles.grammar}`)).not.toBeNull();
  await userEvent.click(word('られた'));
  await userEvent.click(screen.getByRole('button', { name: 'Grammar: 〜れる' }));
  expect(screen.getByRole('tabpanel', { name: /Grammar/ })).toHaveTextContent('〜れる');
});

it('leaves a word split if one of its endings has no name', async () => {
  answer('/meanings', { ...make, word: '行く', reading: 'いく' });
  const verb = { ...token('行こ', 'いこ', 'N5'), dictionary_form: '行く', reading: 'いく' };
  showWord([verb, token('う', null, null)]);
  expect(word('う')).toBeVisible();
  await userEvent.click(word('行こ'));
  expect(within(screen.getByRole('status')).getByText('行く')).toBeVisible();
});

it('says that a potential verb is a word of its own', async () => {
  answer('/meanings', {
    ...make,
    word: '読める',
    reading: 'よめる',
    meaning: 'to be able to read',
  });
  const verb = {
    ...token('読める', 'よめる', 'N3'),
    forms: ['potential'],
    is_potential_verb: true,
  };
  showWord([verb]);
  await userEvent.click(word('読める'));
  expect(screen.getByRole('status')).toHaveTextContent(
    'potentialcan do; 読める is a word of its own',
  );
});

it('names the past of the copula, without a reading or buttons', async () => {
  answer('/meanings', { ...make, word: 'だ', reading: 'だ', meaning: 'be, is' });
  const copula = { ...token('だっ', null, null), dictionary_form: 'だ', part_of_speech: 'copula' };
  showWord([{ ...copula, forms: ['past'], endings: 1 }, token('た', null, null)]);
  await userEvent.click(word('だった'));
  const card = within(screen.getByRole('status'));
  expect(await card.findByText('be, is')).toBeVisible();
  expect(screen.getByRole('status')).toHaveTextContent(/^だcopula.*だったpast$/);
  expect(card.queryByRole('button', { name: /^Save word/ })).not.toBeInTheDocument();
});
