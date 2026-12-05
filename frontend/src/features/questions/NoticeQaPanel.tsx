import { useState, type FormEvent } from 'react';
import { StatusBanner } from '../../components/common/StatusBanner';
import { ApiError, askNoticeQuestion, setMockModeOverride } from '../../services/api';
import type { NoticeQuestionResponse } from '../../types/wardwise';

interface QaExchange {
  id: string;
  question: string;
  response: NoticeQuestionResponse;
  isMock: boolean;
}

interface NoticeQaPanelProps {
  noticeId: string;
  onSyncMockMode?: () => void;
}

const SAMPLE_QUESTIONS = [
  'What is the submission deadline?',
  'What is the estimated budget?',
  'Which ward or location does this cover?',
];

export function NoticeQaPanel({ noticeId, onSyncMockMode }: NoticeQaPanelProps) {
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<{ message: string; isNetwork: boolean } | null>(null);
  const [exchanges, setExchanges] = useState<QaExchange[]>([]);

  const handleAsk = async (e: FormEvent) => {
    e.preventDefault();

    const trimmed = question.trim();
    if (!trimmed) {
      setAskError({ message: 'Please enter a question about this notice.', isNetwork: false });
      return;
    }

    setAsking(true);
    setAskError(null);

    try {
      const res = await askNoticeQuestion(noticeId, trimmed);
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
      if (err instanceof ApiError) {
        setAskError({ message: err.message, isNetwork: err.isNetworkError });
      } else {
        setAskError({
          message: 'Failed to get an answer for this notice.',
          isNetwork: false,
        });
      }
    } finally {
      setAsking(false);
    }
  };

  return (
    <section className="ww-card" aria-labelledby="ask-ai-heading">
      <div className="ww-badge-row">
        <span className="ww-badge ww-badge-teal">Selected-Document Grounded Q&A</span>
      </div>
      <h2 id="ask-ai-heading" style={{ margin: '0 0 0.35rem', color: 'var(--navy-900)' }}>
        Ask WardWise AI About This Notice
      </h2>
      <p style={{ margin: '0 0 0.85rem', fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
        Questions are answered strictly from this notice. This is an informational summary, not
        official procurement or legal interpretation.
      </p>

      <div className="ww-chip-row" aria-label="Suggested questions">
        {SAMPLE_QUESTIONS.map((sample) => (
          <button
            key={sample}
            type="button"
            className="ww-chip"
            onClick={() => setQuestion(sample)}
            disabled={asking}
          >
            {sample}
          </button>
        ))}
      </div>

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

        {askError ? (
          <StatusBanner
            variant="error"
            message={askError.message}
            actionLabel={askError.isNetwork && onSyncMockMode ? 'Enable Demo / Mock Mode' : undefined}
            onAction={
              askError.isNetwork && onSyncMockMode
                ? () => {
                    setMockModeOverride(true);
                    onSyncMockMode();
                    setAskError(null);
                  }
                : undefined
            }
          />
        ) : null}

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
              <div
                style={{
                  display: 'flex',
                  flexWrap: 'wrap',
                  justifyContent: 'space-between',
                  gap: '0.5rem',
                  marginBottom: '0.5rem',
                }}
              >
                <div style={{ fontWeight: 600, color: 'var(--navy-900)' }}>
                  Question: {ex.question}
                </div>
                <span className={`ww-badge ${ex.isMock ? 'ww-badge-amber' : 'ww-badge-teal'}`}>
                  {ex.isMock ? 'Mock Adapter Response (Not Gemini)' : 'Gemini Grounded Response'}
                </span>
              </div>

              {ex.response.cannotAnswer ? (
                <div className="ww-alert ww-alert-warning" style={{ marginBottom: '0.5rem' }}>
                  <strong>Not Specified in Source:</strong>{' '}
                  {ex.response.answer || 'The source document does not specify this.'}
                </div>
              ) : (
                <p style={{ margin: '0 0 0.65rem' }}>
                  <strong>Answer:</strong> {ex.response.answer}
                </p>
              )}

              {ex.response.evidence.length > 0 ? (
                <div className="ww-stack" style={{ gap: '0.45rem' }}>
                  <div
                    style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--text-muted)' }}
                  >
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
  );
}
