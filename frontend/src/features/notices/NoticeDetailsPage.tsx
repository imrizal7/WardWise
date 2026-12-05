import { useEffect, useState, type FormEvent } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { StatusBanner } from '../../components/common/StatusBanner';
import { ApiError, askNoticeQuestion, getFeed } from '../../services/api';
import type { NoticeQuestionResponse, OfficialNoticeFeedItem } from '../../types/wardwise';

interface QaExchange {
  id: string;
  question: string;
  response: NoticeQuestionResponse;
  isMock: boolean;
}

export function NoticeDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const location = useLocation();
  const stateNotice = (location.state as { notice?: OfficialNoticeFeedItem } | null)?.notice;

  const [notice, setNotice] = useState<OfficialNoticeFeedItem | null>(stateNotice ?? null);
  const [loadingNotice, setLoadingNotice] = useState<boolean>(!stateNotice);
  const [noticeError, setNoticeError] = useState<string | null>(null);

  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const [exchanges, setExchanges] = useState<QaExchange[]>([]);

  useEffect(() => {
    if (stateNotice || !id) return;
    let active = true;

    async function fetchNotice() {
      setLoadingNotice(true);
      setNoticeError(null);
      try {
        const res = await getFeed({ type: 'official_source_notice' });
        const found = res.items.find(
          (item): item is OfficialNoticeFeedItem =>
            item.recordType === 'official_source_notice' && item.id === id
        );
        if (!active) return;
        if (!found) {
          setNoticeError('Notice not found.');
        } else {
          setNotice(found);
        }
      } catch (err) {
        if (!active) return;
        setNoticeError(
          err instanceof ApiError ? err.message : 'Unable to load notice details.'
        );
      } finally {
        if (active) setLoadingNotice(false);
      }
    }

    void fetchNotice();
    return () => {
      active = false;
    };
  }, [id, stateNotice]);

  const handleAsk = async (e: FormEvent) => {
    e.preventDefault();
    if (!notice) return;

    const trimmed = question.trim();
    if (!trimmed) {
      setAskError('Please enter a question about this notice.');
      return;
    }

    setAsking(true);
    setAskError(null);

    try {
      const res = await askNoticeQuestion(notice.id, trimmed);
      setExchanges((prev) => [
        {
          id: `qa-${Date.now()}`,
          question: trimmed,
          response: res.data,
          isMock: res.isMock,
        },
        ...prev,
      ]);
      setQuestion('');
    } catch (err) {
      setAskError(
        err instanceof ApiError
          ? err.message
          : 'Failed to get an answer for this notice.'
      );
    } finally {
      setAsking(false);
    }
  };

  if (loadingNotice) {
    return (
      <div className="ww-card" aria-busy="true">
        Loading notice details...
      </div>
    );
  }

  if (noticeError || !notice) {
    return (
      <div className="ww-stack">
        <StatusBanner variant="error" title="Error" message={noticeError || 'Notice not found.'} />
        <div>
          <Link to="/notices" className="ww-btn ww-btn-secondary" style={{ textDecoration: 'none' }}>
            Back to Notices
          </Link>
        </div>
      </div>
    );
  }

  const { extraction } = notice;

  return (
    <div className="ww-stack">
      <div>
        <Link to="/notices" style={{ fontSize: '0.9rem' }}>
          ← Back to Public Notices
        </Link>
      </div>

      <article className="ww-card ww-card-notice">
        <div className="ww-badge-row">
          <span className="ww-badge ww-badge-navy">Official Source Notice</span>
          <span className="ww-badge ww-badge-teal">
            {notice.aiSummaryLabel || 'AI-Generated Summary'}
          </span>
          {extraction.noticeType ? (
            <span className="ww-badge ww-badge-slate">{extraction.noticeType}</span>
          ) : null}
        </div>

        <h1 className="ww-page-title" style={{ marginBottom: '0.5rem' }}>
          {extraction.title || extraction.projectName || 'Public Notice'}
        </h1>

        <p style={{ margin: '0 0 1rem', color: 'var(--text-secondary)' }}>
          <strong>Original Document / Source:</strong>{' '}
          {notice.sourceUrl ? (
            <a href={notice.sourceUrl} target="_blank" rel="noreferrer">
              {notice.sourceUrl}
            </a>
          ) : (
            <span>Not provided</span>
          )}
        </p>

        <div className="ww-meta-grid" style={{ marginBottom: '1.15rem' }}>
          <div>
            <div className="ww-meta-item-label">Issuing Authority</div>
            <div className="ww-meta-item-value">
              {extraction.issuingAuthority || 'Not specified'}
            </div>
          </div>
          <div>
            <div className="ww-meta-item-label">Publication Date</div>
            <div className="ww-meta-item-value">
              {extraction.publishedDate || 'Not specified'}
            </div>
          </div>
          <div>
            <div className="ww-meta-item-label">Deadline</div>
            <div className="ww-meta-item-value">{extraction.deadline || 'Not specified'}</div>
          </div>
          <div>
            <div className="ww-meta-item-label">Project Name</div>
            <div className="ww-meta-item-value">{extraction.projectName || 'Not specified'}</div>
          </div>
          <div>
            <div className="ww-meta-item-label">Location</div>
            <div className="ww-meta-item-value">{extraction.location || 'Not specified'}</div>
          </div>
          <div>
            <div className="ww-meta-item-label">Budget</div>
            <div className="ww-meta-item-value">{extraction.budgetText || 'Not specified'}</div>
          </div>
          {extraction.tenderReference ? (
            <div>
              <div className="ww-meta-item-label">Tender Reference</div>
              <div className="ww-meta-item-value">{extraction.tenderReference}</div>
            </div>
          ) : null}
        </div>

        <div className="ww-grid-2" style={{ marginBottom: '1rem' }}>
          <div className="ww-card" style={{ backgroundColor: 'var(--bg-page)' }}>
            <h2 style={{ margin: '0 0 0.45rem', fontSize: '1rem', color: 'var(--navy-900)' }}>
              English Summary
            </h2>
            <p style={{ margin: 0 }}>
              {extraction.summaryEn || 'No English summary was provided for this notice.'}
            </p>
          </div>

          <div className="ww-card" style={{ backgroundColor: 'var(--bg-page)' }}>
            <h2 style={{ margin: '0 0 0.45rem', fontSize: '1rem', color: 'var(--navy-900)' }}>
              नेपाली सारांश (Nepali Summary)
            </h2>
            <p style={{ margin: 0 }}>
              {extraction.summaryNe || 'नेपाली सारांश उपलब्ध छैन।'}
            </p>
          </div>
        </div>

        {extraction.keyPoints.length > 0 ? (
          <div style={{ marginBottom: '1rem' }}>
            <h2 style={{ margin: '0 0 0.45rem', fontSize: '1rem', color: 'var(--navy-900)' }}>
              Key Points
            </h2>
            <ul style={{ margin: 0, paddingLeft: '1.25rem' }}>
              {extraction.keyPoints.map((point, idx) => (
                <li key={idx} style={{ marginBottom: '0.25rem' }}>
                  {point}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {extraction.uncertainties.length > 0 || extraction.missingFields.length > 0 ? (
          <div className="ww-alert ww-alert-warning">
            {extraction.uncertainties.length > 0 ? (
              <div style={{ marginBottom: '0.35rem' }}>
                <strong>Flagged Uncertainties:</strong> {extraction.uncertainties.join(' · ')}
              </div>
            ) : null}
            {extraction.missingFields.length > 0 ? (
              <div>
                <strong>Fields Not Specified in Source:</strong>{' '}
                {extraction.missingFields.join(', ')}
              </div>
            ) : null}
          </div>
        ) : null}
      </article>

      <section className="ww-card" aria-labelledby="ask-ai-heading">
        <div className="ww-badge-row">
          <span className="ww-badge ww-badge-teal">Selected-Document Grounded Q&A</span>
        </div>
        <h2 id="ask-ai-heading" style={{ margin: '0 0 0.35rem', color: 'var(--navy-900)' }}>
          Ask WardWise AI About This Notice
        </h2>
        <p style={{ margin: '0 0 1rem', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          Questions are answered strictly from this notice. This is an informational summary, not
          official procurement or legal interpretation.
        </p>

        <form onSubmit={handleAsk} className="ww-stack">
          <div className="ww-field" style={{ marginBottom: 0 }}>
            <label htmlFor="notice-question" className="ww-label">
              Your Question
            </label>
            <textarea
              id="notice-question"
              className="ww-textarea"
              rows={2}
              placeholder="e.g., What is the submission deadline, or which ward does this cover?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              disabled={asking}
            />
          </div>

          {askError ? <StatusBanner variant="error" message={askError} /> : null}

          <div>
            <button type="submit" className="ww-btn ww-btn-teal" disabled={asking}>
              {asking ? 'Checking Notice...' : 'Ask WardWise AI'}
            </button>
          </div>
        </form>

        {exchanges.length > 0 ? (
          <div className="ww-stack" style={{ marginTop: '1.25rem' }}>
            {exchanges.map((ex) => (
              <div
                key={ex.id}
                className="ww-card"
                style={{ backgroundColor: 'var(--bg-page)', padding: '1rem' }}
              >
                <div style={{ marginBottom: '0.5rem', fontWeight: 600, color: 'var(--navy-900)' }}>
                  Question: {ex.question}
                </div>

                {ex.response.cannotAnswer ? (
                  <div className="ww-alert ww-alert-warning" style={{ marginBottom: '0.5rem' }}>
                    <strong>Not Specified in Source:</strong>{' '}
                    {ex.response.answer || 'The source document does not specify this.'}
                  </div>
                ) : (
                  <p style={{ margin: '0 0 0.65rem' }}>
                    <strong>AI Answer{ex.isMock ? ' (Mock Mode)' : ''}:</strong>{' '}
                    {ex.response.answer}
                  </p>
                )}

                {ex.response.evidence.length > 0 ? (
                  <div className="ww-stack" style={{ gap: '0.45rem' }}>
                    <div style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-muted)' }}>
                      Source Evidence
                    </div>
                    {ex.response.evidence.map((ev, index) => (
                      <div key={index} className="ww-evidence-box">
                        <div style={{ fontWeight: 600, marginBottom: '0.15rem' }}>
                          {ev.page !== null ? `Page ${ev.page}` : 'Source Reference'}
                          {ev.section ? ` · ${ev.section}` : ''}
                        </div>
                        <div style={{ color: 'var(--text-secondary)' }}>“{ev.quote}”</div>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ))}
          </div>
        ) : null}
      </section>
    </div>
  );
}
