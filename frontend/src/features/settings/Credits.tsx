import { Card } from '../../components/Card';
import styles from './SettingsPage.module.css';

export const Credits = () => {
  return (
    <Card>
      <h2>Sources and credits</h2>
      <dl className={styles.credits}>
        <div>
          <dt>Articles</dt>
          <dd>
            <a href="https://ja.wikinews.org/">Japanese Wikinews</a>,{' '}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Each lesson names
            its article.
          </dd>
        </div>
        <div>
          <dt>Stories</dt>
          <dd>
            <a href="http://scp-jp.wikidot.com/">SCP Foundation Japan</a>, by its authors,{' '}
            <a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a> (some 4.0),
            from the <a href="https://huggingface.co/datasets/TeamDelta/scp-wiki-jp">scp-wiki-jp</a>{' '}
            dataset by TeamDelta,{' '}
            <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Each lesson
            names its author. The adapted lessons are CC BY-SA 4.0 too.
          </dd>
        </div>
        <div>
          <dt>Books</dt>
          <dd>
            <a href="https://tadoku.org/japanese/free-books/">free Tadoku books</a> by{' '}
            <span lang="ja">NPO多言語多読</span>,{' '}
            <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a>, shown
            unmodified. Each lesson names the authors.
          </dd>
        </div>
        <div>
          <dt>Dictionary</dt>
          <dd>
            This app uses the{' '}
            <a href="https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project">
              JMdict
            </a>{' '}
            dictionary file, the property of the{' '}
            <a href="https://www.edrdg.org/">
              Electronic Dictionary Research and Development Group
            </a>
            , used under the Group&apos;s{' '}
            <a href="https://www.edrdg.org/edrdg/licence.html">licence</a> (CC BY-SA 4.0).
          </dd>
        </div>
        <div>
          <dt>Word levels</dt>
          <dd>
            The JLPT word list, for example from{' '}
            <a href="https://www.kaggle.com/datasets/robinpourtaud/jlpt-words-by-level">
              JLPT vocabulary by level
            </a>{' '}
            by Robin Pourtaud, CC BY-NC 4.0, from the lists by Jonathan Waller (tanos.co.uk).
          </dd>
        </div>
        <div>
          <dt>Voices</dt>
          <dd>
            <a href="https://voicevox.hiroshiba.jp/">VOICEVOX</a>. The player names the voice of
            each lesson.
          </dd>
        </div>
      </dl>
    </Card>
  );
};
