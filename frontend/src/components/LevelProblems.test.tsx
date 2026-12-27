import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { LevelProblems } from './LevelProblems';

it('lists each grammar pattern apart from the problem', () => {
  const issue = {
    phrase: '以上に気持ちがいい',
    pattern: '〜以上に',
    level: 'N2',
    suggestion: 'よりも気持ちがいい',
  };
  const rewrite = '"以上に気持ちがいい" (〜以上に, N2) -> よりも気持ちがいい';
  const problems = [
    `Grammar above N3; rewrite these phrases: ${rewrite}`,
    `Too many patterns: 3 different, at most 2 allowed. Rewrite at least 1 of: ${rewrite}`,
  ];
  render(<LevelProblems grade={{ problems, offending_grammar: [issue] }} />);
  expect(screen.getByText('Grammar above N3; rewrite these phrases.')).toBeVisible();
  expect(
    screen.getByText(
      'Too many patterns: 3 different, at most 2 allowed. Rewrite at least 1 of these.',
    ),
  ).toBeVisible();
  const item = screen.getByRole('listitem');
  expect(item).toHaveTextContent('Pattern〜以上に about N2');
  expect(item).toHaveTextContent('Suggestionよりも気持ちがいい');
});

it('shows other problems as they are', () => {
  render(<LevelProblems grade={{ problems: ['Too hard: "施行" (N1)'], offending_grammar: [] }} />);
  expect(screen.getByText('Too hard: "施行" (N1)')).toBeVisible();
  expect(screen.queryByRole('list')).not.toBeInTheDocument();
});
