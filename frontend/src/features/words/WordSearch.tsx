import { useState } from 'react';
import type { WordEntry } from '../../api/types';
import { Button } from '../../components/Button';
import { SearchField } from '../../components/SearchField';
import { matches } from '../../utils/search';
import styles from './WordsPage.module.css';
import { WordTable, type WordTableProps } from './WordTable';

/** The words in a table, with a search above it. */
export const WordSearch = <T extends WordEntry>({ words, ...table }: WordTableProps<T>) => {
  const [query, setQuery] = useState('');
  const found = words.filter((word) => matches(query, word.word, word.reading, word.meaning));
  return (
    <>
      <div className={styles.search}>
        <SearchField
          label="Search"
          placeholder="Word, reading or meaning"
          value={query}
          onChange={setQuery}
        />
      </div>
      {found.length > 0 ? (
        <WordTable key={query} words={found} {...table} />
      ) : (
        <section role="status" className={styles.empty}>
          <h2>
            Nothing matches <span lang="ja">&quot;{query.trim()}&quot;</span>
          </h2>
          <p>Search looks at the word, its reading and its meaning.</p>
          <Button onClick={() => setQuery('')}>Clear search</Button>
        </section>
      )}
    </>
  );
};
