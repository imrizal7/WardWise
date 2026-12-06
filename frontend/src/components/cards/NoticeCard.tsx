import { Link, useNavigate } from 'react-router-dom';
import { isSafeHttpUrl } from '../../services/api';
import type { OfficialNoticeFeedItem } from '../../types/wardwise';

interface NoticeCardProps {
  item: OfficialNoticeFeedItem;
}

export function NoticeCard({ item }: NoticeCardProps) {
  const navigate = useNavigate();
  const { extraction } = item;
  const title = extraction.title || extraction.projectName || 'Untitled Public Notice';
  const detailPath = `/notices/${encodeURIComponent(item.id)}`;

  const handleCardClick = () => {
    navigate(detailPath, { state: { notice: item } });
  };

  return (
    <article
      className="ww-card ww-card-notice ww-card-interactive"
      onClick={handleCardClick}
    >
      <div className="ww-badge-row">
        <span className="ww-badge ww-badge-navy">Official Source Notice</span>
        <span className="ww-badge ww-badge-teal">
          {item.aiSummaryLabel || 'AI-Generated Summary'}
        </span>
        {extraction.noticeType ? (
          <span className="ww-badge ww-badge-slate">{extraction.noticeType}</span>
        ) : null}
      </div>

      <h3 style={{ margin: '0 0 0.35rem', fontSize: '1.15rem', color: 'var(--navy-900)' }}>
        <Link
          to={detailPath}
          state={{ notice: item }}
          onClick={(e) => e.stopPropagation()}
        >
          {title}
        </Link>
      </h3>

      <p style={{ margin: '0 0 0.75rem', fontSize: '0.88rem', color: 'var(--text-secondary)' }}>
        <strong>Issuing Authority:</strong>{' '}
        {extraction.issuingAuthority || 'Not specified in source'} ·{' '}
        <strong>Published:</strong> {extraction.publishedDate || 'Not specified'}
        {extraction.deadline ? (
          <>
            {' '}
            · <strong>Deadline:</strong> {extraction.deadline}
          </>
        ) : null}
      </p>

      {extraction.summaryEn ? (
        <p style={{ margin: '0 0 0.75rem', color: 'var(--text-primary)' }}>{extraction.summaryEn}</p>
      ) : (
        <p style={{ margin: '0 0 0.75rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
          No English summary available.
        </p>
      )}

      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.75rem',
          paddingTop: '0.65rem',
          borderTop: '1px solid var(--border-color)',
          fontSize: '0.86rem',
        }}
      >
        <div style={{ color: 'var(--text-secondary)' }}>
          <strong>Location:</strong> {extraction.location || 'Not specified'}
          {extraction.budgetText ? (
            <>
              {' '}
              · <strong>Budget:</strong> {extraction.budgetText}
            </>
          ) : null}
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem', alignItems: 'center' }}>
          {isSafeHttpUrl(item.sourceUrl) ? (
            <a
              href={item.sourceUrl}
              target="_blank"
              rel="noreferrer"
              onClick={(e) => e.stopPropagation()}
            >
              Original Source Document
            </a>
          ) : (
            <span style={{ color: 'var(--text-muted)' }}>No external URL provided</span>
          )}
          <Link
            to={detailPath}
            state={{ notice: item }}
            className="ww-btn ww-btn-primary ww-btn-sm"
            style={{ textDecoration: 'none' }}
            onClick={(e) => e.stopPropagation()}
          >
            View Details & Ask AI
          </Link>
        </div>
      </div>
    </article>
  );
}
