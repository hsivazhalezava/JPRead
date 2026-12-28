import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { TabList } from './TabList';
import { TabPanel } from './TabPanel';

it('is tied to the open tab of its list', () => {
  const tabs = [
    { value: 'a', label: 'First' },
    { value: 'b', label: 'Second' },
  ];
  render(
    <>
      <TabList id="x" label="Lists" tabs={tabs} open="b" onOpen={vi.fn()} />
      <TabPanel id="x" open="b">
        Text
      </TabPanel>
    </>,
  );
  const panel = screen.getByRole('tabpanel', { name: 'Second' });
  expect(panel).toHaveTextContent('Text');
  expect(screen.getByRole('tab', { selected: true })).toHaveAttribute('aria-controls', panel.id);
});
