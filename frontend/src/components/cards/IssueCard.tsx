import { ISSUE_CATEGORY_LABELS, type CitizenIssueFeedItem } from '../../types/wardwise';

interface IssueCardProps {
  item: CitizenIssueFeedItem;
}

export function IssueCard({ item }: IssueCardProps) {
  const categoryLabel = ISSUE_CATEGORY_LABELS[item.category] || item.category;
  const reportedDate = item.createdAt ? new Date(item.createdAt).toLocaleDateString() : 'Recent';

  return (
    <article className="ww-card ww-card-issue">
      <div className="ww-badge-row">
        <span className="ww-badge ww-badge-teal">Citizen-Submitted Report</span>
        <span className="ww-badge ww-badge-amber">Status: {item.status || 'awaiting_review'}</span>
        <span className="ww-badge ww-badge-slate">{categoryLabel}</span>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem', alignItems: 'flex-start' }}>
        <div style={{ flex: '1 1 280px' }}>
          <p style={{ margin: '0 0 0.45rem', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
            <strong>Location:</strong> {item.location}
            {item.ward ? ` (${item.ward})` : ''} · <strong>Reported:</strong> {reportedDate}
          </p>

          <p style={{ margin: '0 0 0.6rem', color: 'var(--text-primary)' }}>{item.description}</p>

          {item.aiSummary ? (
            <div
              style={{
                backgroundColor: 'var(--bg-page)',
                padding: '0.55rem 0.75rem',
                borderRadius: 'var(--radius-sm)',
                fontSize: '0.86rem',
                color: 'var(--text-secondary)',
              }}
            >
              <strong>AI-Generated Neutral Summary:</strong> {item.aiSummary}
            </div>
          ) : null}
        </div>

        {item.photoUrl ? (
          <img
            src={item.photoUrl}
            alt={`Citizen report at ${item.location}`}
            className="ww-photo-preview"
            style={{ width: '160px', height: '115px' }}
          />
        ) : null}
      </div>
    </article>
  );
}
