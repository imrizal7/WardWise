import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { NoticeCard } from '../../components/cards/NoticeCard';
import { StatusBanner } from '../../components/common/StatusBanner';
import { ApiError, getFeed, setMockModeOverride } from '../../services/api';
import type { OfficialNoticeFeedItem } from '../../types/wardwise';

interface NoticesListPageProps {
  mockMode: boolean;
  onSyncMockMode: () => void;
}

export function NoticesListPage({ mockMode, onSyncMockMode }: NoticesListPageProps) {
  const [notices, setNotices] = useState<OfficialNoticeFeedItem[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ message: string; isNetwork: boolean } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const refreshNotices = useCallback(() => {
    setLoading(true);
    setError(null);
    setReloadTick((t) => t + 1);
  }, []);

  useEffect(() => {
    let active = true;

    async function fetchNotices() {
      try {
        const res = await getFeed({ type: 'official_source_notice' });
        if (!active) return;
        const onlyNotices = res.items.filter(
          (item): item is OfficialNoticeFeedItem => item.recordType === 'official_source_notice'
        );
        setNotices(onlyNotices);
        setError(null);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError) {
          setError({ message: err.message, isNetwork: err.isNetworkError });
        } else {
          setError({ message: 'Failed to load public notices.', isNetwork: false });
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void fetchNotices();
    return () => {
      active = false;
    };
  }, [mockMode, reloadTick]);

  const filtered = notices.filter((notice) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    const e = notice.extraction;
    return (
      (e.title || '').toLowerCase().includes(q) ||
      (e.issuingAuthority || '').toLowerCase().includes(q) ||
      (e.location || '').toLowerCase().includes(q) ||
      (e.projectName || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="ww-stack">
      <div className="ww-page-header">
        <div>
          <h1 className="ww-page-title">Public Notices</h1>
          <p className="ww-page-subtitle">
            Reviewed, source-linked public notices with English and Nepali summaries and grounded
            document Q&A.
          </p>
        </div>
        <Link
          to="/admin/import"
          className="ww-btn ww-btn-primary"
          style={{ textDecoration: 'none' }}
        >
          Import & Analyze Notice
        </Link>
      </div>

      <div className="ww-toolbar">
        <div style={{ flex: '1 1 260px' }}>
          <label htmlFor="notice-search" className="ww-label" style={{ display: 'none' }}>
            Search notices
          </label>
          <input
            id="notice-search"
            type="search"
            className="ww-input"
            placeholder="Filter by title, authority, project, or ward..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      {error ? (
        <StatusBanner
          variant="error"
          title="Unable to Load Notices"
          message={error.message}
          actionLabel={error.isNetwork ? 'Enable Demo / Mock Mode' : 'Retry'}
          onAction={
            error.isNetwork
              ? () => {
                  setMockModeOverride(true);
                  onSyncMockMode();
                }
              : refreshNotices
          }
        />
      ) : null}

      {loading ? (
        <div className="ww-card" aria-busy="true">
          Loading notices...
        </div>
      ) : null}

      {!loading && !error && filtered.length === 0 ? (
        <div className="ww-empty">
          <h3 style={{ marginTop: 0, color: 'var(--navy-900)' }}>No notices found</h3>
          <p>Import a public notice PDF in Admin / Notice Import or clear your search filter.</p>
        </div>
      ) : null}

      {!loading && !error && filtered.length > 0 ? (
        <div className="ww-stack">
          {filtered.map((item) => (
            <NoticeCard key={item.id} item={item} />
          ))}
        </div>
      ) : null}
    </div>
  );
}
