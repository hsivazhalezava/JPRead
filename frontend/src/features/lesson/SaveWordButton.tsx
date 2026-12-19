import type { SavedWords } from './useSavedWords';

interface SaveWordButtonProps {
  word: string;
  reading: string;
  savedWords: SavedWords;
}

export const SaveWordButton = ({ word, reading, savedWords }: SaveWordButtonProps) => {
  const label = savedWords.isSaved(word, reading) ? 'Saved' : 'Save word';
  return (
    <button
      type="button"
      aria-label={`${label}: ${word}`}
      disabled={!savedWords.ready}
      onClick={() => savedWords.toggle(word, reading)}
    >
      {label}
    </button>
  );
};
