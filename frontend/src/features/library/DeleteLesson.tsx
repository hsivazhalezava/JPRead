import { useEffect, useRef, useState, type RefObject } from 'react';
import { remove } from '../../api/client';
import { apiPaths } from '../../api/paths';
import { Source, type LessonSummary } from '../../api/types';
import { Button } from '../../components/Button';
import { ErrorText } from '../../components/ErrorText';
import { Modal } from '../../components/Modal';
import { Notice } from '../../components/Notice';
import { Switch } from '../../components/Switch';
import { useAction } from '../../hooks/useAction';
import { forgetTranslations } from '../lesson/useTranslationWork';
import styles from './DeleteLesson.module.css';
import { DeletionDetails } from './DeletionDetails';
import { textAfterDeletion } from './textAfterDeletion';

interface DeleteLessonProps {
  /** The lesson to ask about. Null if there is none, and the dialog is closed. */
  lesson: LessonSummary | null;
  allLessons: LessonSummary[];
  onClose: () => void;
  onDeleted: () => void;
}

/** Asks before a lesson is deleted, and says when it is done. */
export const DeleteLesson = ({ lesson, allLessons, onClose, onDeleted }: DeleteLessonProps) => {
  const [deleted, setDeleted] = useState<LessonSummary | null>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const deletedNote = useRef<HTMLDivElement>(null);
  const ofText = allLessons.filter((l) => l.article_id === lesson?.article_id);
  // As on the server: while its part has another version, a lesson is deleted alone.
  const hasOtherVersion = ofText.some((l) => l.part === lesson?.part && l.id !== lesson.id);
  const lessons = lesson && hasOtherVersion ? [lesson] : ofText;

  // The button that opened the dialog goes with its row, and the keyboard focus with it.
  useEffect(() => {
    if (deleted) deletedNote.current?.focus();
  }, [deleted]);

  return (
    <>
      {deleted && (
        <Notice ref={deletedNote} tone="ok" role="status" tabIndex={-1}>
          Deleted: <span lang="ja">{deleted.title}</span>
        </Notice>
      )}
      <Modal
        title={lessons.length > 1 ? `Delete ${lessons.length} lessons?` : 'Delete this lesson?'}
        open={lesson !== null}
        initialFocus={cancelButton} // so that pressing Enter twice deletes nothing
        onClose={onClose}
      >
        {lesson && (
          <Question
            lesson={lesson}
            lessons={lessons}
            hasOtherVersion={hasOtherVersion}
            cancelButton={cancelButton}
            onCancel={onClose}
            onDeleted={() => {
              setDeleted(lesson);
              onClose();
              onDeleted();
            }}
          />
        )}
      </Modal>
    </>
  );
};

interface QuestionProps {
  lesson: LessonSummary;
  /** The lessons that are deleted: all of its text, or only this one if it has another version. */
  lessons: LessonSummary[];
  hasOtherVersion: boolean;
  cancelButton: RefObject<HTMLButtonElement | null>;
  onCancel: () => void;
  onDeleted: () => void;
}

const Question = ({
  lesson,
  lessons,
  hasOtherVersion,
  cancelButton,
  onCancel,
  onDeleted,
}: QuestionProps) => {
  const [offerAgain, setOfferAgain] = useState(false);
  const { busy, error, run } = useAction();

  const deleteLessons = () =>
    void run(async () => {
      await remove(apiPaths.lessonDeletion(lesson.id, offerAgain));
      lessons.forEach(({ id }) => forgetTranslations(id));
      onDeleted();
    });

  return (
    <>
      <p lang="ja" className={styles.title}>
        {lesson.title}
      </p>
      <DeletionDetails lesson={lesson} lessons={lessons} hasOtherVersion={hasOtherVersion} />
      <div className={styles.offer}>
        {hasOtherVersion ? (
          <p className={styles.note}>
            Only this version is deleted. The text has another one, which stays.
          </p>
        ) : (
          <>
            <Switch checked={offerAgain} onChange={setOfferAgain} describedBy="text-after-deletion">
              Offer this {lesson.source === Source.TADOKU ? 'book' : 'text'} again
            </Switch>
            <p id="text-after-deletion" className={styles.note}>
              {textAfterDeletion(lesson, lessons, offerAgain)}
            </p>
          </>
        )}
        <p className={styles.warning}>This cannot be undone.</p>
      </div>
      <ErrorText error={error} />
      <div className={styles.footer}>
        <Button variant="danger" busy={busy} onClick={deleteLessons}>
          {lessons.length > 1 ? `Delete ${lessons.length} lessons` : 'Delete lesson'}
        </Button>
        <Button ref={cancelButton} onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </>
  );
};
