import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { LessonFooter } from './LessonFooter';

const url = 'https://scp-jp.wikidot.com/scp-1-jp';
const by = (version: string) => `https://creativecommons.org/licenses/by-sa/${version}/`;

it('has short links in place of the addresses in the credits', () => {
  const attribution =
    `"SCP-1-JP" by author, SCP Foundation Japan, ${url}, CC BY-SA 3.0 (${by('3.0')}). ` +
    `Adapted for language learners; this version is CC BY-SA 4.0 (${by('4.0')}).`;
  const { container } = render(
    <LessonFooter
      lesson={{ attribution, url, dictionary_credit: null }}
      linkText="Original story"
      voice="VOICEVOX:x"
    />,
  );
  expect(container).toHaveTextContent(
    '"SCP-1-JP" by author, SCP Foundation Japan, CC BY-SA 3.0. Adapted for language learners; ' +
      'this version is CC BY-SA 4.0. Original story. Voice: VOICEVOX:x.',
  );
  const links = screen.getAllByRole('link').map((a) => [a.textContent, a.getAttribute('href')]);
  expect(links).toEqual([
    ['CC BY-SA 3.0', by('3.0')],
    ['CC BY-SA 4.0', by('4.0')],
    ['Original story', url],
  ]);
});

it('has no link for a pasted text', () => {
  const attribution = '"Title", text you pasted. Private: for your own study only.';
  render(
    <LessonFooter
      lesson={{ attribution, url: null, dictionary_credit: null }}
      linkText="Original"
    />,
  );
  expect(screen.getByText(attribution)).toBeVisible();
  expect(screen.queryByRole('link')).not.toBeInTheDocument();
});
