import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { IssueCard } from '../../components/cards/IssueCard';
import { IssueDetailModal } from '../../components/cards/IssueDetailModal';
import { NoticeCard } from '../../components/cards/NoticeCard';
import { StatusBanner } from '../../components/common/StatusBanner';
import { ApiError, getFeed, setMockModeOverride } from '../../services/api';
import type { CitizenIssueFeedItem, FeedFilterType, FeedItem } from '../../types/wardwise';

interface CommunityFeedPageProps {
  mockMode: boolean;
  onSyncMockMode: () => void;
}

const DEFAULT_WARDS = ['Ward 1', 'Ward 2', 'Ward 3', 'Ward 4', 'Ward 5', 'Ward 10'];

export function CommunityFeedPage({ mockMode, onSyncMockMode }: CommunityFeedPageProps) {
  const [filterType, setFilterType] = useState<FeedFilterType>('all');
  const [selectedWard, setSelectedWard] = useState<string>('all');
  const [items, setItems] = useState<FeedItem[]>([]);
  const [selectedIssue, setSelectedIssue] = useState<CitizenIssueFeedItem | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<{ message: string; isNetwork: boolean } | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const wardOptions = useMemo(() => {
    const discovered = new Set<string>(DEFAULT_WARDS);
    for (const item of items) {
      if (item.recordType === 'citizen_issue_report' && item.ward) {
        discovered.add(item.ward);
      } else if (item.recordType === 'official_source_notice' && item.extraction.location) {
        const match = item.extraction.location.match(/Ward\s*\d+/i);
        if (match) {
          discovered.add(match[0]);
        }
      }
    }
    return [
      { value: 'all', label: 'All Wards / Locations' },
      ...Array.from(discovered)
        .sort()
        .map((w) => ({ value: w, label: w })),
    ];
  }, [items]);

  const refreshFeed = useCallback(() => {
    setLoading(true);
    setError(null);
    setReloadTick((t) => t + 1);
  }, []);

  useEffect(() => {
    let active = true;

    async function fetchFeed() {
      try {
        const res = await getFeed({ type: filterType, ward: selectedWard });
        if (!active) return;
        setItems(res.items);
        setError(null);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError) {
          setError({ message: err.message, isNetwork: err.isNetworkError });
        } else {
          setError({ message: 'Failed to load community feed.', isNetwork: false });
        }
        setItems([]);
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void fetchFeed();
    return () => {
      active = false;
    };
  }, [filterType, selectedWard, mockMode, reloadTick]);

  const counts = useMemo(() => {
    const notices = items.filter((i) => i.recordType === 'official_source_notice').length;
    const reports = items.filter((i) => i.recordType === 'citizen_issue_report').length;
    return { total: items.length, notices, reports };
  }, [items]);

  const handleEnableMock = () => {
    setMockModeOverride(true);
    onSyncMockMode();
  };

  return (
    <div className="ww-stack">
      <div className="ww-page-header">
        <div>
          <h1 className="ww-page-title">Community Civic Feed</h1>
          <p className="ww-page-subtitle">
            Source-linked public notices alongside citizen-submitted local issue reports.
          </p>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem' }}>
          <Link to="/report" className="ww-btn ww-btn-teal" style={{ textDecoration: 'none' }}>
            + Report an Issue
          </Link>
          <Link
            to="/admin/import"
            className="ww-btn ww-btn-secondary"
            style={{ textDecoration: 'none' }}
          >
            Import Notice (Demo Admin)
          </Link>
        </div>
      </div>

      <div className="ww-toolbar" role="region" aria-label="Feed filters">
        <div className="ww-filter-tabs" role="tablist" aria-label="Post type filter">
          <button
            type="button"
            role="tab"
            aria-selected={filterType === 'all'}
            className={`ww-tab${filterType === 'all' ? ' active' : ''}`}
            onClick={() => setFilterType('all')}
          >
            All Posts
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={filterType === 'official_source_notice'}
            className={`ww-tab${filterType === 'official_source_notice' ? ' active' : ''}`}
            onClick={() => setFilterType('official_source_notice')}
          >
            Government Notices
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={filterType === 'citizen_issue_report'}
            className={`ww-tab${filterType === 'citizen_issue_report' ? ' active' : ''}`}
            onClick={() => setFilterType('citizen_issue_report')}
          >
            Citizen Reports
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
          <label htmlFor="ward-selector" className="ww-label" style={{ margin: 0 }}>
            Ward / Location:
          </label>
          <select
            id="ward-selector"
            className="ww-select"
            style={{ width: 'auto', minWidth: '190px' }}
            value={selectedWard}
            onChange={(e) => setSelectedWard(e.target.value)}
          >
            {wardOptions.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error ? (
        <StatusBanner
          variant="error"
          title="Connection Error"
          message={error.message}
          actionLabel={error.isNetwork ? 'Enable Demo / Mock Mode' : 'Retry'}
          onAction={error.isNetwork ? handleEnableMock : refreshFeed}
        />
      ) : null}

      {loading ? (
        <div className="ww-card" aria-busy="true">
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>Loading community feed...</p>
        </div>
      ) : null}

      {!loading && !error && items.length === 0 ? (
        <div className="ww-empty">
          <h3 style={{ marginTop: 0, color: 'var(--navy-900)' }}>No matching posts found</h3>
          <p style={{ marginBottom: '1rem' }}>
            Try selecting another ward or switching the post filter to All Posts.
          </p>
          <button
            type="button"
            className="ww-btn ww-btn-secondary"
            onClick={() => {
              setFilterType('all');
              setSelectedWard('all');
            }}
          >
            Reset Filters
          </button>
        </div>
      ) : null}

      {!loading && !error && items.length > 0 ? (
        <>
          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Showing {counts.total} item{counts.total === 1 ? '' : 's'} ({counts.notices} notice
            {counts.notices === 1 ? '' : 's'}, {counts.reports} citizen report
            {counts.reports === 1 ? '' : 's'})
          </div>
          <div className="ww-stack">
            {items.map((item) =>
              item.recordType === 'official_source_notice' ? (
                <NoticeCard key={item.id} item={item} />
              ) : (
                <IssueCard key={item.id} item={item} onSelect={setSelectedIssue} />
              )
            )}
          </div>
        </>
      ) : null}

      <IssueDetailModal issue={selectedIssue} onClose={() => setSelectedIssue(null)} />
    </div>
  );
}
