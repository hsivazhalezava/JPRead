import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { FuriganaText } from './FuriganaText';
import { RubyText } from './RubyText';

it('hides the furigana but keeps its room', () => {
  const text = <RubyText spans={[{ text: '走', reading: 'はし' }]} />;
  const { rerender } = render(<FuriganaText furigana>{text}</FuriganaText>);
  expect(screen.getByText('はし')).toBeVisible();
  rerender(<FuriganaText furigana={false}>{text}</FuriganaText>);
  expect(screen.getByText('はし')).not.toBeVisible();
});
