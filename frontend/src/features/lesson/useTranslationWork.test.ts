import { renderHook } from '@testing-library/react';
import { expect, it } from 'vitest';
import { useTranslationWork } from './useTranslationWork';

it.each(['{', '[]', '{"answers": 1}'])('starts empty when the stored value is %s', (stored) => {
  localStorage.setItem('translations:run1', stored);
  const { result } = renderHook(() => useTranslationWork('run1', []));
  expect(result.current[0]).toEqual({ answers: {}, revealed: [] });
});

it('takes translations sent to the coach from the server, unless there is a newer one here', () => {
  localStorage.setItem('translations:run1', '{"answers": {"1": "Newer."}, "revealed": [1]}');
  const sent = [1, 2].map((sentence) => ({
    sentence,
    translation: 'Sent.',
    verdict: 'right' as const,
    comment: '',
  }));
  const { result } = renderHook(() => useTranslationWork('run1', sent));
  expect(result.current[0]).toEqual({ answers: { 1: 'Newer.', 2: 'Sent.' }, revealed: [1] });
});
