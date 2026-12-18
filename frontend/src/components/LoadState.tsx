interface LoadStateProps {
  error: string | null;
  onRetry: () => void;
}

/** What a screen shows until its data is there. */
export const LoadState = ({ error, onRetry }: LoadStateProps) => {
  if (error === null) return <p role="status">Loading...</p>;
  return (
    <div role="alert">
      <p>{error}</p>
      <button type="button" onClick={onRetry}>
        Try again
      </button>
    </div>
  );
};
