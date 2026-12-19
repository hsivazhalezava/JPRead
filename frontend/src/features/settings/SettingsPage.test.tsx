import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { accept, answer, makeSettings } from '../../test/helpers';
import { SettingsPage } from './SettingsPage';

it('saves the level and the voice as soon as they change', async () => {
  answer('/settings', makeSettings());
  const saved = accept('put', '/settings', makeSettings({ level: 'N2' }));
  render(<SettingsPage />);
  expect(await screen.findByRole('radio', { name: 'N3' })).toBeChecked();
  expect(screen.getByText('16 of 20')).toBeVisible();

  await userEvent.click(screen.getByRole('radio', { name: 'N2' }));
  await expect
    .poll(() => screen.getByRole<HTMLInputElement>('radio', { name: 'N2' }).checked)
    .toBe(true);
  expect(screen.getByRole('status')).toHaveTextContent('Saved. New lessons will be at N2.');
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Voice' }), '3');
  await expect.poll(() => saved).toEqual([{ level: 'N2' }, { speaker: 3 }]);
});

it('keeps the old value and says why when saving fails', async () => {
  answer('/settings', makeSettings());
  accept('put', '/settings', { detail: 'VOICEVOX does not answer.' }, 503);
  render(<SettingsPage />);
  await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Voice' }), '3');
  expect(await screen.findByRole('alert')).toHaveTextContent('VOICEVOX does not answer.');
  expect(screen.getByRole('combobox', { name: 'Voice' })).toHaveValue('21');
  expect(screen.getByRole('status')).toBeEmptyDOMElement();
});

it('works without the audio service', async () => {
  answer('/settings', makeSettings({ voice: { speaker: 21, credit: null, available: [] } }));
  render(<SettingsPage />);
  expect(await screen.findByText(/VOICEVOX\) does not answer/)).toBeVisible();
});

it('changes what is left out of stories', async () => {
  answer('/settings', makeSettings());
  const changed = makeSettings({ exclude: ['sexual_content'] });
  const saved = accept('put', '/settings', changed);
  render(<SettingsPage />);
  const option = await screen.findByRole('checkbox', { name: 'Graphic self-harm' });
  expect(option).toBeChecked();

  await userEvent.click(option);
  await expect.poll(() => saved).toEqual([{ exclude: ['sexual_content'] }]);
  await expect
    .poll(
      () => screen.getByRole<HTMLInputElement>('checkbox', { name: 'Graphic self-harm' }).checked,
    )
    .toBe(false);
  expect(screen.getByRole('checkbox', { name: 'Sexual content' })).toBeChecked();
});

it('shows the planned rotation as disabled and credits JMdict', async () => {
  answer('/settings', makeSettings());
  render(<SettingsPage />);
  expect(await screen.findByRole('combobox', { name: 'Sunday' })).toBeDisabled();
  expect(
    screen.getByRole('link', { name: /Electronic Dictionary Research and Development Group/ }),
  ).toBeVisible();
});
