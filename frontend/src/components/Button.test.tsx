import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { Button } from './Button';

it('cannot be pressed while it is busy or disabled', async () => {
  const onClick = vi.fn();
  const { rerender } = render(<Button onClick={onClick}>Save</Button>);
  const button = screen.getByRole('button', { name: 'Save' });
  await userEvent.click(button);
  expect(onClick).toHaveBeenCalledOnce();

  rerender(
    <Button busy onClick={onClick}>
      Save
    </Button>,
  );
  expect(button).toHaveAttribute('aria-busy', 'true');
  await userEvent.click(button);
  rerender(
    <Button disabled onClick={onClick}>
      Save
    </Button>,
  );
  expect(button).not.toHaveAttribute('aria-busy');
  await userEvent.click(button);
  expect(onClick).toHaveBeenCalledOnce();
});

it('submits a form only when asked to', async () => {
  const onSubmit = vi.fn((event: { preventDefault: () => void }) => event.preventDefault());
  render(
    <form onSubmit={onSubmit}>
      <Button>Plain</Button>
      <Button type="submit">Send</Button>
    </form>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Plain' }));
  expect(onSubmit).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Send' }));
  expect(onSubmit).toHaveBeenCalledOnce();
});
