import { Button } from './Button';
import { pageCount, pageNumbers } from './pages';
import styles from './Pager.module.css';

interface PagerProps {
  label: string;
  noun: string; // plural
  total: number;
  size: number;
  page: number; // from 0
  onPageChange: (page: number) => void;
}

/** Nothing if everything fits on one page. */
export const Pager = ({ label, noun, total, size, page, onPageChange }: PagerProps) => {
  const pages = pageCount(total, size);
  if (pages === 1) return null;
  const from = page * size;
  return (
    <nav aria-label={label} className={styles.pager}>
      <span className={styles.range} role="status">
        {from + 1}-{Math.min(from + size, total)} of {total} {noun}
      </span>
      <div className={styles.buttons}>
        <Button size="small" disabled={page === 0} onClick={() => onPageChange(page - 1)}>
          Previous
        </Button>
        {pageNumbers(page, pages).map((n, i) =>
          n === null ? (
            <span key={i === 1 ? 'gap-start' : 'gap-end'}>...</span>
          ) : (
            <Button
              key={n}
              size="small"
              variant={n === page ? 'primary' : 'secondary'}
              className={styles.page}
              aria-label={`Page ${n + 1}`}
              aria-current={n === page ? 'page' : undefined}
              onClick={() => onPageChange(n)}
            >
              {n + 1}
            </Button>
          ),
        )}
        <Button size="small" disabled={page === pages - 1} onClick={() => onPageChange(page + 1)}>
          Next
        </Button>
      </div>
    </nav>
  );
};
