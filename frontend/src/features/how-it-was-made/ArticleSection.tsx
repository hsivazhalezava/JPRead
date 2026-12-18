import type { Making, MakingArticle } from '../../api/types';
import { formatDate } from '../../utils/format';

interface ArticleSectionProps {
  article: MakingArticle;
  making: Pick<Making, 'part' | 'parts_total' | 'curator_reason'>;
  heading: string;
}

export const ArticleSection = ({ article, making, heading }: ArticleSectionProps) => {
  const { part, parts_total: partsTotal, curator_reason: reason } = making;
  return (
    <section>
      <h2>{heading}</h2>
      <p>
        <ArticleTitle article={article} />
        {partsTotal !== null && partsTotal > 1 && `, part ${part} of ${partsTotal}`}
      </p>
      <p>
        By <span lang="ja">{article.author}</span>, {article.licence}
        {article.published_on && `, originally published ${formatDate(article.published_on)}`}
      </p>
      {reason && <p>Why this one: {reason}</p>}
      {article.content_tags.length > 0 && <p>Tags: {article.content_tags.join(', ')}</p>}
    </section>
  );
};

const ArticleTitle = ({ article }: Pick<ArticleSectionProps, 'article'>) => {
  if (!article.url) return <span lang="ja">{article.title}</span>;
  return (
    <a href={article.url} lang="ja">
      {article.title}
    </a>
  );
};
