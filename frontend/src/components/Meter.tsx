import styles from './Meter.module.css';

interface MeterProps {
  value: number;
  max: number;
}

/** A bar only. Put the numbers beside it as text. */
export const Meter = ({ value, max }: MeterProps) => {
  return <progress aria-hidden="true" className={styles.meter} value={value} max={max} />;
};
