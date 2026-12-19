import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { SegmentedControl } from './SegmentedControl';

const SPEEDS = [
  { value: 1, label: '1x' },
  { value: 1.25, label: '1.25x' },
];

it('marks the chosen option and reports another one', async () => {
  const onChange = vi.fn();
  render(<SegmentedControl label="Speed" options={SPEEDS} value={1} onChange={onChange} />);
  expect(screen.getByRole('group', { name: 'Speed' })).toBeVisible();
  expect(screen.getByRole('button', { pressed: true })).toHaveTextContent('1x');
  await userEvent.click(screen.getByRole('button', { name: '1.25x' }));
  expect(onChange).toHaveBeenCalledExactlyOnceWith(1.25);
});
