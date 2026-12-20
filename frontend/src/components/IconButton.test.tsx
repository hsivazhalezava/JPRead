import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { IconButton } from './IconButton';

it('has a name, since it shows only an icon', async () => {
  const onClick = vi.fn();
  render(
    <IconButton label="Back 10 s" onClick={onClick}>
      -10
    </IconButton>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Back 10 s' }));
  expect(onClick).toHaveBeenCalledOnce();
});
