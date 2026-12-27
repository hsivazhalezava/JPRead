import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { StepPanel } from './StepPanel';

it('shows the content, Next and the side column, and takes the focus if asked to', () => {
  render(
    <StepPanel
      frame={{ next: <button>Next</button>, footer: null, focusOnOpen: true }}
      toolbar="Tools"
      aside="Words"
      asideLabel="Glossary"
    >
      Text
    </StepPanel>,
  );
  expect(screen.getByText('Tools')).toBeVisible();
  expect(screen.getByRole('complementary', { name: 'Glossary' })).toHaveTextContent('Words');
  expect(document.activeElement).toHaveTextContent('TextNext');
});
