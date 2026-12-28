import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { Modal } from './Modal';

it('closes on a press outside, but not inside', () => {
  const onClose = vi.fn();
  render(
    <Modal title="Sure?" open onClose={onClose}>
      <p>Text</p>
    </Modal>,
  );
  fireEvent.pointerDown(screen.getByText('Text'));
  expect(onClose).not.toHaveBeenCalled();
  fireEvent.pointerDown(screen.getByRole('dialog', { name: 'Sure?' }));
  expect(onClose).toHaveBeenCalledOnce();
});
