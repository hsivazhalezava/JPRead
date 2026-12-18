import { render } from '@testing-library/react';
import { expect, it } from 'vitest';
import { RubyText } from './RubyText';

it('puts readings in ruby and leaves the rest as text', () => {
  const { container } = render(
    <RubyText
      spans={[
        { text: '走', reading: 'はし' },
        { text: 'る', reading: null },
      ]}
    />,
  );
  expect(container.innerHTML).toBe('<ruby>走<rt>はし</rt></ruby>る');
});
