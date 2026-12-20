import { Button } from '../../components/Button';
import type { SavedWords } from './useSavedWords';

interface SaveWordButtonProps {
  word: string;
  reading: string;
  savedWords: SavedWords;
  small?: boolean;
  className?: string;
}

export const SaveWordButton = ({
  word,
  reading,
  savedWords,
  small,
  className,
}: SaveWordButtonProps) => {
  const saved = savedWords.isSaved(word, reading);
  const label = saved ? 'Saved' : 'Save word';
  return (
    <Button
      variant={saved ? 'primary' : 'secondary'}
      small={small}
      className={className}
      aria-label={`${label}: ${word}`}
      disabled={!savedWords.ready}
      onClick={() => savedWords.toggle(word, reading)}
    >
      {label}
    </Button>
  );
};
