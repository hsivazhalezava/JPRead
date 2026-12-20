import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { SidePanel } from './SidePanel';

it('keeps what was typed while it is closed', async () => {
  const onClose = vi.fn();
  const panel = (open: boolean) => (
    <SidePanel title="Paste" open={open} onClose={onClose}>
      <input aria-label="Title" />
    </SidePanel>
  );
  const { rerender } = render(panel(false));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  rerender(panel(true));
  await userEvent.type(screen.getByRole('textbox', { name: 'Title' }), 'Diary');
  fireEvent.pointerDown(screen.getByRole('textbox', { name: 'Title' }));
  expect(onClose).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole('button', { name: 'Close' }));
  expect(onClose).toHaveBeenCalledOnce();

  rerender(panel(false));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  rerender(panel(true));
  expect(screen.getByRole('textbox', { name: 'Title' })).toHaveValue('Diary');
  fireEvent.pointerDown(screen.getByRole('dialog', { name: 'Paste' }));
  expect(onClose).toHaveBeenCalledTimes(3); // the button, the close event, outside
});
