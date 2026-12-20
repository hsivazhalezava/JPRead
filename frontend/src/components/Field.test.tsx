import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { Field } from './Field';

it('names the control and describes it with the hint', () => {
  const { rerender } = render(
    <Field label="Title" hint="Only you see it.">
      {(control) => <input {...control} />}
    </Field>,
  );
  expect(screen.getByRole('textbox', { name: 'Title' })).toHaveAccessibleDescription(
    'Only you see it.',
  );
  rerender(<Field label="Title">{(control) => <input {...control} />}</Field>);
  expect(screen.getByRole('textbox', { name: 'Title' })).not.toHaveAttribute('aria-describedby');
});

it('still names the control when the label is hidden', () => {
  render(
    <Field label="Title" labelHidden>
      {(control) => <input {...control} />}
    </Field>,
  );
  expect(screen.getByRole('textbox', { name: 'Title' })).toBeVisible();
});
