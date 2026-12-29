import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { makeSummary } from '../test/helpers';
import { LessonLabels } from './LessonLabels';

it('shows every label that applies, and nothing without any', () => {
  const { container, rerender } = render(<LessonLabels lesson={makeSummary()} />);
  expect(container).toBeEmptyDOMElement();
  rerender(
    <LessonLabels
      lesson={makeSummary({
        part: 2,
        parts_total: 3,
        is_remake: true,
        harder_than_requested: true,
        length_off_target: true,
        generated_in_dev_mode: true,
      })}
      isOutdated
    />,
  );
  expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
    'Part 2 of 3',
    'Outdated',
    'Remake',
    'Harder than requested',
    'Length off target',
    'Lite: made with the cheaper model',
  ]);
});
