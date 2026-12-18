interface ErrorTextProps {
  error: string | null;
}

/** Nothing if there is no error. */
export const ErrorText = ({ error }: ErrorTextProps) => {
  return error && <p role="alert">{error}</p>;
};
