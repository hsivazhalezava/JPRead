import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { Popover } from './Popover';

it('opens with its button, and closes with Escape or a press elsewhere', async () => {
  render(
    <>
      <Popover text="Why?" label="Why about N3?">
        <p>An estimate.</p>
      </Popover>
      <p>Elsewhere</p>
    </>,
  );
  const button = screen.getByRole('button', { name: 'Why about N3?' });
  expect(button).toHaveAttribute('aria-expanded', 'false');

  await userEvent.click(button);
  expect(screen.getByText('An estimate.')).toBeVisible();
  await userEvent.click(screen.getByText('An estimate.'));
  expect(button).toHaveAttribute('aria-expanded', 'true');
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByText('An estimate.')).not.toBeInTheDocument();

  await userEvent.click(button);
  await userEvent.click(screen.getByText('Elsewhere'));
  expect(screen.queryByText('An estimate.')).not.toBeInTheDocument();
});

it('closes when the focus moves elsewhere', async () => {
  render(
    <>
      <Popover text="Why?">
        <p>An estimate.</p>
      </Popover>
      <button type="button">Next</button>
    </>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Why?' }));
  await userEvent.click(screen.getByText('An estimate.'));
  await userEvent.tab();
  await userEvent.tab();
  expect(screen.getByRole('button', { name: 'Next' })).toHaveFocus();
  expect(screen.queryByText('An estimate.')).not.toBeInTheDocument();
});
