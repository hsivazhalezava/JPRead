import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Tab, TabBar } from './Tabs';

it('takes its roles from the caller', () => {
  render(
    <TabBar role="tablist" aria-label="Drafts">
      <Tab role="tab" aria-selected>
        Draft 1
      </Tab>
    </TabBar>,
  );
  expect(screen.getByRole('tablist', { name: 'Drafts' })).toBeVisible();
  expect(screen.getByRole('tab', { selected: true })).toHaveTextContent('Draft 1');
});
