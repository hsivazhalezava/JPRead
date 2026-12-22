import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { makeSettings } from '../../test/helpers';
import { SpendingSection } from './SpendingSection';

const show = (changes = {}, disabled = false) => {
  const onLimitChange = vi.fn();
  const spending = { ...makeSettings().spending, ...changes };
  render(<SpendingSection spending={spending} disabled={disabled} onLimitChange={onLimitChange} />);
  return onLimitChange;
};

it('sends a changed limit', async () => {
  const onLimitChange = show();
  const limit = screen.getByRole('spinbutton', { name: 'Monthly limit in EUR' });
  await userEvent.clear(limit);
  await userEvent.type(limit, '7.5');
  await userEvent.click(screen.getByRole('button', { name: 'Save limit' }));
  expect(onLimitChange).toHaveBeenCalledExactlyOnceWith(7.5);
});

it('shows nothing left when the limit is lower than what was spent', () => {
  show({ spent: 3, limit: 2 });
  expect(screen.getByText('€3.00 spent')).toBeVisible();
  expect(screen.getByText('€0.00 of €2.00 left')).toBeVisible();
});

it('cannot be saved while another change is being saved', async () => {
  show({}, true);
  await userEvent.type(screen.getByRole('spinbutton'), '0');
  expect(screen.getByRole('button', { name: 'Save limit' })).toBeDisabled();
});
