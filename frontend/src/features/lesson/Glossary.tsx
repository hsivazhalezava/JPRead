import type { GlossaryItem } from '../../api/types';

interface GlossaryProps {
  items: GlossaryItem[];
}

export const Glossary = ({ items }: GlossaryProps) => {
  if (items.length === 0) return null;
  return (
    <section>
      <h2>Glossary</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">Word</th>
            <th scope="col">Reading</th>
            <th scope="col">Meaning</th>
            <th scope="col">Level</th>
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
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
};
