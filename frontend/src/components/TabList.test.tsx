import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { expect, it } from 'vitest';
import { TabList } from './TabList';

const TABS = [
  { value: 'a', label: 'First' },
  { value: 'b', label: 'Second' },
  { value: 'c', label: 'Third' },
] as const;

const Example = () => {
  const [open, setOpen] = useState<'a' | 'b' | 'c'>('a');
  return <TabList id="x" label="Lists" tabs={TABS} open={open} onOpen={setOpen} />;
};

it('opens a tab with a click, and with the arrow keys, Home and End', async () => {
  render(<Example />);
  const expectOpen = (name: string) => {
    expect(screen.getByRole('tab', { selected: true })).toHaveTextContent(name);
    expect(screen.getByRole('tab', { name })).toHaveFocus();
  };
  await userEvent.click(screen.getByRole('tab', { name: 'Second' }));
  expectOpen('Second');
  for (const [key, name] of [
    ['ArrowRight', 'Third'],
    ['ArrowRight', 'First'],
    ['ArrowLeft', 'Third'],
    ['Home', 'First'],
    ['End', 'Third'],
  ] as const) {
    await userEvent.keyboard(`{${key}}`);
    expectOpen(name);
  }
});

it('is one stop for the Tab key', async () => {
  render(<Example />);
  await userEvent.tab();
  expect(screen.getByRole('tab', { name: 'First' })).toHaveFocus();
  await userEvent.tab();
  expect(document.body).toHaveFocus();
});
