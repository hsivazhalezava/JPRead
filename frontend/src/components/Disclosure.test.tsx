import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { Disclosure } from './Disclosure';

it('shows its content once it is opened', async () => {
  render(
    <Disclosure summary="All messages">
      <p>Draft 1</p>
    </Disclosure>,
  );
  expect(screen.getByText('Draft 1')).not.toBeVisible();
  await userEvent.click(screen.getByText('All messages'));
  expect(screen.getByText('Draft 1')).toBeVisible();
});
