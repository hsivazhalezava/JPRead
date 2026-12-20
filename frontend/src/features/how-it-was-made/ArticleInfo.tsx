import type { MakingArticle } from '../../api/types';
import { formatDate } from '../../utils/format';

interface ArticleInfoProps {
  article: MakingArticle;
  reason: string | null;
}

/** The text or book that was picked, and why. */
export const ArticleInfo = ({ article, reason }: ArticleInfoProps) => {
  return (
    <>
      <p>
        {article.url ? (
          <a href={article.url} lang="ja">
            {article.title}
          </a>
        ) : (
          <span lang="ja">{article.title}</span>
        )}
      </p>
      <p>
        By <span lang="ja">{article.author}</span>, {article.licence}
        {article.published_on && `, originally published ${formatDate(article.published_on)}`}
      </p>
      {reason && <p>Why this one: {reason}</p>}
      {article.content_tags.length > 0 && <p>Tags: {article.content_tags.join(', ')}</p>}
    </>
  );
};
