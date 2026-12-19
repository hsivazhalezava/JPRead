import { Notice } from './Notice';

interface ErrorTextProps {
  error: string | null;
}

/** Nothing if there is no error. */
export const ErrorText = ({ error }: ErrorTextProps) => {
  return (
    error && (
      <Notice tone="bad" role="alert">
        {error}
      </Notice>
    )
  );
};
