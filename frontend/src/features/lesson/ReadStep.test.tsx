import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { TextLesson } from '../../api/types';
import { answer, makeLesson } from '../../test/helpers';
import { ReadStep } from './ReadStep';

const show = (changes: Partial<TextLesson> = {}, current: number | null = 0) => {
  return render(
    <ReadStep lesson={makeLesson(changes)} current={current} furigana onFuriganaChange={vi.fn()} />,
  );
};

const word = (text: string) => screen.getByRole('button', { name: new RegExp(text) });

it('marks the current sentence and the doubtful reading', () => {
  const { container } = show();
  expect(container.querySelector('[aria-current]')).toHaveTextContent('会社');
  expect(screen.getByText('[check reading]')).toBeVisible();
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

it('shows the original text from N3 up only', async () => {
  const { unmount } = show();
  await userEvent.click(screen.getByRole('checkbox', { name: 'Original text' }));
  expect(screen.getByText('元の記事。')).toBeVisible();
  unmount();
  show({ target_level: 'N4' });
  expect(screen.queryByRole('checkbox', { name: 'Original text' })).not.toBeInTheDocument();
});

it('lists the glossary and the grammar notes', () => {
  show();
  expect(screen.getByRole('rowheader', { name: '発表' })).toBeVisible();
  expect(screen.getByText(/Marks the subject/)).toBeVisible();
});

it('closes a kept card on a click outside, not on one inside', async () => {
  show();
  await userEvent.click(word('発表'));
  await userEvent.click(screen.getByText('announcement', { selector: '[role=status] *' }));
  expect(screen.getByRole('status')).toBeVisible();
  await userEvent.click(screen.getByRole('heading', { name: 'Grammar' }));
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
});
