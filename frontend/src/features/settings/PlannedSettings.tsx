import { Card } from '../../components/Card';
import { Chip } from '../../components/Chip';
import styles from './SettingsPage.module.css';

/** Placeholder: the rotation is not built yet, see docs/ROADMAP.md. */
export const PlannedSettings = () => {
  return (
    <Card>
      <div className={styles.planned}>
        <h2>Weekly rotation</h2>
        <Chip>Not available yet</Chip>
      </div>
      <p className={styles.hint}>
        A source for each day of the week. For now, choose the source on the Today screen when you
        make a lesson.
      </p>
    </Card>
  );
};
