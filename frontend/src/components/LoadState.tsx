import { Button } from './Button';
import { Notice } from './Notice';

interface LoadStateProps {
  error: string | null;
  onRetry: () => void;
}

/** What a screen shows until its data is there. */
export const LoadState = ({ error, onRetry }: LoadStateProps) => {
  if (error === null) return <Notice role="status">Loading...</Notice>;
  return (
    <Notice tone="bad" role="alert">
      <p>{error}</p>
      <Button onClick={onRetry}>Try again</Button>
    </Notice>
  );
};
