import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { makeSentences } from '../../test/helpers';
import { SentenceBar } from './SentenceBar';
import styles from './SentenceBar.module.css';

const [template] = makeSentences();
if (!template) throw new Error('no sentences');
// The last one has no audio.
const sentences = [1, 2, 3, 4].map((index) => ({
  ...template,
  index,
  audio_url: index < 4 ? `/api/audio/${index}.wav` : null,
}));

const show = () => {
  render(<SentenceBar sentences={sentences} current={1} paragraphs={new Set([0, 2])} />);
  return screen.getByTestId('sentence-bar');
};

/** Which parts, from 0, have the class. */
const marked = (bar: HTMLElement, name: string | undefined) => {
  if (!name) throw new Error('no such class');
  return [...bar.children].flatMap((part, i) => (part.classList.contains(name) ? [i] : []));
};

it('has one part for each sentence, hidden from screen readers', () => {
  const bar = show();
  expect(bar.children).toHaveLength(4);
  expect(bar).toHaveAttribute('aria-hidden', 'true');
});

it('marks the played, current and silent sentences and the paragraphs', () => {
  const bar = show();
  expect(marked(bar, styles.played)).toEqual([0]);
  expect(marked(bar, styles.current)).toEqual([1]);
  expect(marked(bar, styles.missing)).toEqual([3]);
  expect(marked(bar, styles.paragraph)).toEqual([0, 2]);
});
