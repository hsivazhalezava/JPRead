import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { StepPanel } from './StepPanel';

it('shows the content, its end and the side column, and takes the focus if asked to', () => {
  render(
    <StepPanel
      frame={{ end: <p>Credits</p>, focusOnOpen: true, openStep: vi.fn() }}
      toolbar="Tools"
      aside="Words"
      asideLabel="Glossary"
    >
      Text
    </StepPanel>,
  );
  expect(screen.getByText('Tools')).toBeVisible();
  expect(screen.getByRole('complementary', { name: 'Glossary' })).toHaveTextContent('Words');
  expect(document.activeElement).toHaveTextContent('TextCredits');
});
