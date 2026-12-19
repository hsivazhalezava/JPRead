import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { RadioGroup } from './RadioGroup';

const LEVELS = [
  { value: 'N4', label: 'N4' },
  { value: 'N3', label: 'N3' },
];

it('reports the option that is picked', async () => {
  const onChange = vi.fn();
  const { rerender } = render(
    <RadioGroup legend="Level" options={LEVELS} value={null} onChange={onChange}>
      <p>For new lessons.</p>
    </RadioGroup>,
  );
  expect(screen.getByRole('group', { name: 'Level' })).toHaveTextContent('For new lessons.');
  expect(screen.queryByRole('radio', { checked: true })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('radio', { name: 'N3' }));
  expect(onChange).toHaveBeenCalledExactlyOnceWith('N3');

  rerender(<RadioGroup legend="Level" options={LEVELS} value="N3" disabled onChange={onChange} />);
  expect(screen.getByRole('radio', { name: 'N3' })).toBeChecked();
  expect(screen.getByRole('radio', { name: 'N4' })).toBeDisabled();
});
