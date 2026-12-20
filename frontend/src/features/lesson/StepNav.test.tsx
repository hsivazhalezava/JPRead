import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import type { LessonStep } from '../../api/types';
import { NextStep, StepNav } from './StepNav';

const STEPS: LessonStep[] = ['listen', 'read'];

it('marks the open step and goes to another one', async () => {
  const onStepChange = vi.fn();
  render(<StepNav steps={STEPS} step="listen" onStepChange={onStepChange} />);
  expect(screen.getByRole('button', { name: '1. Listen' })).toHaveAttribute('aria-current', 'step');
  await userEvent.click(screen.getByRole('button', { name: '1. Listen' })); // open already
  await userEvent.click(screen.getByRole('button', { name: '2. Read' }));
  expect(onStepChange).toHaveBeenCalledExactlyOnceWith('read');
});

it('offers the next step, if there is one', () => {
  const { rerender } = render(<NextStep steps={STEPS} step="listen" onStepChange={vi.fn()} />);
  expect(screen.getByRole('button', { name: 'Next: Read' })).toBeVisible();
  rerender(<NextStep steps={STEPS} step="read" onStepChange={vi.fn()} />);
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});
