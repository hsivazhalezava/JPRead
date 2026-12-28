import { formatDateTime } from '../utils/format';

interface DateTimeProps {
  iso: string;
}

/** Shows the time in the browser's timezone. */
export const DateTime = ({ iso }: DateTimeProps) => {
  return <time dateTime={iso}>{formatDateTime(iso)}</time>;
};
