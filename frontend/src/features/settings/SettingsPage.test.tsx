import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { expect, it, vi } from 'vitest';
import { accept, answer, makeSettings, server } from '../../test/helpers';
import { SettingsPage } from './SettingsPage';

it('saves the level and the voice as soon as they change', async () => {
  answer('/settings', makeSettings());
  const saved = accept('put', '/settings', makeSettings({ level: 'N2' }));
  render(<SettingsPage />);
  expect(await screen.findByRole('radio', { name: 'N3' })).toBeChecked();
  expect(screen.getByText('16 of 20 requests left')).toBeVisible();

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

it('says why the voice cannot be changed without the audio service', async () => {
  answer('/settings', makeSettings({ voice: { speaker: 21, credit: null, available: [] } }));
  render(<SettingsPage />);
  expect(await screen.findByText(/VOICEVOX\) does not answer/)).toBeVisible();
  expect(screen.getByRole('combobox', { name: 'Voice' })).toBeDisabled();

  answer('/settings', makeSettings());
  await userEvent.click(screen.getByRole('button', { name: 'Check again' }));
  await expect
    .poll(() => screen.getByRole('combobox', { name: 'Voice' }).hasAttribute('disabled'))
    .toBe(false);
});

it('says when checking again did not help', async () => {
  const off = makeSettings({ voice: { speaker: 21, credit: null, available: [] } });
  answer('/settings', off);
  render(<SettingsPage />);
  const check = await screen.findByRole('button', { name: 'Check again' });
  await userEvent.click(check);
  expect(await screen.findByText('Still no answer.')).toBeVisible();

  server.use(http.get('*/api/settings', () => HttpResponse.error()));
  await userEvent.click(check);
  expect(await screen.findByRole('alert')).toHaveTextContent('The server does not answer.');
  expect(screen.queryByText('Still no answer.')).not.toBeInTheDocument();
});

it('takes the saved message away after 4 seconds', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  answer('/settings', makeSettings());
  accept('put', '/settings', makeSettings({ level: 'N2' }));
  render(<SettingsPage />);
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  await user.click(await screen.findByRole('radio', { name: 'N2' }));
  expect(await screen.findByText(/^Saved\./)).toBeVisible();
  act(() => {
    vi.advanceTimersByTime(3000);
  });
  expect(screen.getByText(/^Saved\./)).toBeVisible();
  act(() => {
    vi.advanceTimersByTime(1000);
  });
  expect(screen.queryByText(/^Saved\./)).not.toBeInTheDocument();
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

it('says that the rotation is not available and credits JMdict', async () => {
  answer('/settings', makeSettings());
  render(<SettingsPage />);
  expect(await screen.findByText('Not available yet')).toBeVisible();
  expect(
    screen.getByRole('link', { name: /Electronic Dictionary Research and Development Group/ }),
  ).toBeVisible();
});
