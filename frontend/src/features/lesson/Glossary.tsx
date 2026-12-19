import type { GlossaryItem } from '../../api/types';
import { ErrorText } from '../../components/ErrorText';
import { Table } from '../../components/Table';
import { SaveWordButton } from './SaveWordButton';
import type { SavedWords } from './useSavedWords';

interface GlossaryProps {
  items: GlossaryItem[];
  savedWords: SavedWords;
}

export const Glossary = ({ items, savedWords }: GlossaryProps) => {
  if (items.length === 0) return null;
  return (
    <section>
      <h2>Glossary</h2>
      <ErrorText error={savedWords.error} />
      <Table>
        <thead>
          <tr>
            <th scope="col">Word</th>
            <th scope="col">Reading</th>
            <th scope="col">Meaning</th>
            <th scope="col">Level</th>
            <th scope="col">My words</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.word}>
              <th scope="row" lang="ja">
                {item.word}
              </th>
              <td lang="ja">{item.reading}</td>
              <td>{item.meaning ?? 'No meaning found'}</td>
              <td>{item.level ? `about ${item.level}` : 'not listed'}</td>
              <td>
                <SaveWordButton word={item.word} reading={item.reading} savedWords={savedWords} />
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
    </section>
  );
};
