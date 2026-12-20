import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { Switch } from './Switch';

it('asks for the other state', async () => {
  const onChange = vi.fn();
  const { rerender } = render(
    <Switch checked={false} onChange={onChange}>
      Furigana
    </Switch>,
  );
  const control = screen.getByRole('switch', { name: 'Furigana' });
  expect(control).not.toBeChecked();
  await userEvent.click(control);
  expect(onChange).toHaveBeenLastCalledWith(true);
  rerender(
    <Switch checked onChange={onChange}>
      Furigana
    </Switch>,
  );
  expect(control).toBeChecked();
  await userEvent.click(control);
  expect(onChange).toHaveBeenLastCalledWith(false);
});

it('can be disabled, with a reason', () => {
  render(
    <>
      <Switch checked={false} onChange={vi.fn()} disabled describedBy="why">
        Original
      </Switch>
      <p id="why">There is none.</p>
    </>,
  );
  expect(screen.getByRole('switch')).toBeDisabled();
  expect(screen.getByRole('switch')).toHaveAccessibleDescription('There is none.');
});
