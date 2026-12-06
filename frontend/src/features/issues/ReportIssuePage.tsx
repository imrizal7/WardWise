import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { StatusBanner } from '../../components/common/StatusBanner';
import { analyzeIssue, ApiError, createIssue } from '../../services/api';
import {
  ISSUE_CATEGORY_LABELS,
  type CitizenIssueFeedItem,
  type IssueAnalysisResponse,
  type IssueCategory,
} from '../../types/wardwise';

const CATEGORY_OPTIONS = Object.entries(ISSUE_CATEGORY_LABELS) as [IssueCategory, string][];

export function ReportIssuePage() {
  const [description, setDescription] = useState('');
  const [location, setLocation] = useState('');
  const [ward, setWard] = useState('');
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreviewUrl, setPhotoPreviewUrl] = useState<string | null>(null);

  const [analyzing, setAnalyzing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [analysis, setAnalysis] = useState<IssueAnalysisResponse | null>(null);
  const [analysisIsMock, setAnalysisIsMock] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<IssueCategory>('other');
  const [confirmed, setConfirmed] = useState(false);
  const [submittedReport, setSubmittedReport] = useState<CitizenIssueFeedItem | null>(null);

  useEffect(() => {
    return () => {
      if (photoPreviewUrl) {
        URL.revokeObjectURL(photoPreviewUrl);
      }
    };
  }, [photoPreviewUrl]);

  const handlePhotoChange = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0] || null;
    if (photoPreviewUrl) {
      URL.revokeObjectURL(photoPreviewUrl);
    }

    if (!file) {
      setPhotoFile(null);
      setPhotoPreviewUrl(null);
      return;
    }

    if (!file.type.startsWith('image/')) {
      setError('Please select a valid image file (PNG, JPG, WebP).');
      setPhotoFile(null);
      setPhotoPreviewUrl(null);
      return;
    }

    setPhotoFile(file);
    setPhotoPreviewUrl(URL.createObjectURL(file));
  };

  const handleAnalyze = async () => {
    setError(null);
    setSubmittedReport(null);

    if (description.trim().length < 10) {
      setError('Please describe the local issue in at least 10 characters before analyzing.');
      return;
    }
    if (!location.trim()) {
      setError('Please provide the ward or nearby landmark.');
      return;
    }

    setAnalyzing(true);
    try {
      const combinedLocation = ward.trim() ? `${ward.trim()}, ${location.trim()}` : location.trim();
      const res = await analyzeIssue(description.trim(), combinedLocation, photoFile);
      setAnalysis(res.data);
      setSelectedCategory(res.data.category);
      setAnalysisIsMock(res.isMock);
      setConfirmed(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to analyze the issue.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!description.trim() || !location.trim()) {
      setError('Description and ward/landmark are required.');
      return;
    }
    if (!analysis) {
      setError('Please click "Analyze Issue" first so you can review the suggested category.');
      return;
    }
    if (!confirmed) {
      setError('Please confirm the details and category before saving your report.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await createIssue({
        description: description.trim(),
        location: location.trim(),
        ward: ward.trim() || undefined,
        category: selectedCategory,
        aiSummary: analysis.summary,
        photoFile,
        confirmedByCitizen: true,
      });
      setSubmittedReport(res.item);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to save citizen report.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = () => {
    setDescription('');
    setLocation('');
    setWard('');
    setPhotoFile(null);
    if (photoPreviewUrl) {
      URL.revokeObjectURL(photoPreviewUrl);
    }
    setPhotoPreviewUrl(null);
    setAnalysis(null);
    setConfirmed(false);
    setSubmittedReport(null);
    setError(null);
  };

  return (
    <div className="ww-stack">
      <div className="ww-page-header">
        <div>
          <h1 className="ww-page-title">Report a Local Issue</h1>
          <p className="ww-page-subtitle">
            Share a neighborhood issue with a description, location, and optional photo. AI
            suggests a category, and you confirm before saving.
          </p>
        </div>
      </div>

      <StatusBanner
        variant="info"
        title="Privacy & Scope"
        message="Do not upload faces, vehicle number plates, or sensitive documents. Reports are saved to the WardWise community feed as awaiting_review and are not an official municipal dispatch."
      />

      {error ? <StatusBanner variant="error" title="Error" message={error} /> : null}

      {submittedReport ? (
        <div className="ww-card" style={{ borderLeft: '4px solid var(--green-700)' }}>
          <div className="ww-badge-row">
            <span className="ww-badge ww-badge-teal">Citizen-Submitted</span>
            <span className="ww-badge ww-badge-amber">
              Status: {submittedReport.status}
            </span>
          </div>
          <h2 style={{ margin: '0 0 0.4rem', color: 'var(--navy-900)' }}>
            Report Submitted for Moderator Review
          </h2>
          <p style={{ margin: '0 0 1rem', color: 'var(--text-secondary)' }}>
            Your report ({ISSUE_CATEGORY_LABELS[submittedReport.category]}) at{' '}
            <strong>{submittedReport.location}</strong> has been saved with status{' '}
            <code>{submittedReport.status}</code>. It will appear in the public Community Feed once
            reviewed and approved by a moderator.
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
            <Link to="/" className="ww-btn ww-btn-primary" style={{ textDecoration: 'none' }}>
              View in Community Feed
            </Link>
            <button type="button" className="ww-btn ww-btn-secondary" onClick={handleReset}>
              Submit Another Report
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="ww-stack">
          <section className="ww-card">
            <h2 style={{ margin: '0 0 0.85rem', fontSize: '1.1rem', color: 'var(--navy-900)' }}>
              1. Describe the Issue & Location
            </h2>

            <div className="ww-grid-2">
              <div className="ww-field">
                <label htmlFor="issue-location" className="ww-label">
                  Ward / Landmark <span style={{ color: 'var(--red-700)' }}>*</span>
                </label>
                <input
                  id="issue-location"
                  type="text"
                  className="ww-input"
                  placeholder="e.g., Ward 10, near Vegetable Market Entrance"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  disabled={analyzing || submitting}
                />
              </div>

              <div className="ww-field">
                <label htmlFor="issue-ward" className="ww-label">
                  Ward Number (Optional)
                </label>
                <input
                  id="issue-ward"
                  type="text"
                  className="ww-input"
                  placeholder="e.g., Ward 10"
                  value={ward}
                  onChange={(e) => setWard(e.target.value)}
                  disabled={analyzing || submitting}
                />
              </div>
            </div>

            <div className="ww-field">
              <label htmlFor="issue-description" className="ww-label">
                Issue Description <span style={{ color: 'var(--red-700)' }}>*</span>
              </label>
              <textarea
                id="issue-description"
                className="ww-textarea"
                rows={4}
                placeholder="Describe what you observed (e.g., blocked roadside drain causing water pooling after rain)..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                disabled={analyzing || submitting}
              />
            </div>

            <div className="ww-field">
              <label htmlFor="issue-photo" className="ww-label">
                Photo (Optional)
              </label>
              <input
                id="issue-photo"
                type="file"
                accept="image/*"
                className="ww-input"
                onChange={handlePhotoChange}
                disabled={analyzing || submitting}
              />
              <span className="ww-hint">
                Avoid capturing people&apos;s faces, license plates, or private documents.
              </span>
            </div>

            {photoPreviewUrl && photoFile ? (
              <div style={{ marginBottom: '1rem' }}>
                <div
                  style={{
                    display: 'flex',
                    flexWrap: 'wrap',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '0.5rem',
                    marginBottom: '0.4rem',
                  }}
                >
                  <div className="ww-label" style={{ margin: 0 }}>
                    Photo Preview ({photoFile.name} ·{' '}
                    {Math.max(1, Math.round(photoFile.size / 1024))} KB)
                  </div>
                  <button
                    type="button"
                    className="ww-btn ww-btn-secondary ww-btn-sm"
                    onClick={() => {
                      URL.revokeObjectURL(photoPreviewUrl);
                      setPhotoFile(null);
                      setPhotoPreviewUrl(null);
                    }}
                    disabled={analyzing || submitting}
                  >
                    Remove Photo
                  </button>
                </div>
                <img
                  src={photoPreviewUrl}
                  alt="Selected issue preview"
                  className="ww-photo-preview"
                />
              </div>
            ) : null}

            <button
              type="button"
              className="ww-btn ww-btn-primary"
              onClick={() => void handleAnalyze()}
              disabled={analyzing || submitting}
            >
              {analyzing ? 'Analyzing Issue...' : 'Analyze Issue'}
            </button>
          </section>

          {analyzing ? (
            <div className="ww-card" aria-busy="true">
              Generating category suggestion and neutral summary...
            </div>
          ) : null}

          {analysis ? (
            <section className="ww-card">
              <div className="ww-badge-row">
                <span className="ww-badge ww-badge-teal">
                  {analysisIsMock ? 'Mock Suggestion Preview' : 'AI Category Suggestion'}
                </span>
                <span className="ww-badge ww-badge-slate">
                  Confidence: {analysis.confidence}
                </span>
              </div>

              <h2 style={{ margin: '0 0 0.75rem', fontSize: '1.1rem', color: 'var(--navy-900)' }}>
                2. Review Suggestion & Confirm Report
              </h2>

              <div className="ww-meta-grid" style={{ marginBottom: '1rem' }}>
                <div>
                  <div className="ww-meta-item-label">Selected Ward</div>
                  <div className="ww-meta-item-value">{ward.trim() || 'Not specified separately'}</div>
                </div>
                <div>
                  <div className="ww-meta-item-label">Landmark / Location</div>
                  <div className="ww-meta-item-value">{location.trim()}</div>
                </div>
                <div>
                  <div className="ww-meta-item-label">AI-Suggested Category</div>
                  <div className="ww-meta-item-value">
                    {ISSUE_CATEGORY_LABELS[analysis.category] || analysis.category} (suggestion only)
                  </div>
                </div>
              </div>

              <div className="ww-grid-2">
                <div className="ww-field">
                  <label htmlFor="issue-category" className="ww-label">
                    Issue Category (Suggested:{' '}
                    {ISSUE_CATEGORY_LABELS[analysis.category] || analysis.category})
                  </label>
                  <select
                    id="issue-category"
                    className="ww-select"
                    value={selectedCategory}
                    onChange={(e) => setSelectedCategory(e.target.value as IssueCategory)}
                    disabled={submitting}
                  >
                    {CATEGORY_OPTIONS.map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="ww-field">
                  <label className="ww-label">AI-Generated Neutral Summary</label>
                  <div
                    style={{
                      padding: '0.6rem 0.75rem',
                      backgroundColor: 'var(--bg-page)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-sm)',
                      fontSize: '0.9rem',
                    }}
                  >
                    {analysis.summary}
                  </div>
                </div>
              </div>

              {analysis.missingDetails.length > 0 ? (
                <div className="ww-alert ww-alert-warning" style={{ marginBottom: '0.9rem' }}>
                  <strong>Helpful Details You Could Add:</strong>
                  <ul style={{ margin: '0.35rem 0 0', paddingLeft: '1.2rem' }}>
                    {analysis.missingDetails.map((detail, idx) => (
                      <li key={idx}>{detail}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {analysis.observations && analysis.observations.length > 0 ? (
                <div className="ww-alert ww-alert-info" style={{ marginBottom: '0.9rem' }}>
                  <strong>Visual Observations:</strong>
                  <ul style={{ margin: '0.35rem 0 0', paddingLeft: '1.2rem' }}>
                    {analysis.observations.map((obs, idx) => (
                      <li key={idx}>{obs}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {analysis.possibleImpact ? (
                <div className="ww-alert ww-alert-info" style={{ marginBottom: '0.9rem' }}>
                  <strong>Possible Impact:</strong> {analysis.possibleImpact}
                </div>
              ) : null}

              {analysis.complaintDraftEn || analysis.complaintDraftNe ? (
                <div className="ww-grid-2" style={{ marginBottom: '0.9rem' }}>
                  {analysis.complaintDraftEn ? (
                    <div className="ww-card" style={{ backgroundColor: 'var(--bg-page)', padding: '0.75rem' }}>
                      <div className="ww-label">Draft Summary (English)</div>
                      <p style={{ margin: 0, fontSize: '0.88rem' }}>{analysis.complaintDraftEn}</p>
                    </div>
                  ) : null}
                  {analysis.complaintDraftNe ? (
                    <div className="ww-card" style={{ backgroundColor: 'var(--bg-page)', padding: '0.75rem' }}>
                      <div className="ww-label">मस्यौदा सारांश (Nepali)</div>
                      <p style={{ margin: 0, fontSize: '0.88rem' }}>{analysis.complaintDraftNe}</p>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {analysis.caveats.length > 0 ? (
                <div className="ww-alert ww-alert-info" style={{ marginBottom: '0.9rem' }}>
                  <strong>Notes:</strong> {analysis.caveats.join(' · ')}
                </div>
              ) : null}

              <div className="ww-field">
                <label
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: '0.55rem',
                    cursor: 'pointer',
                    fontSize: '0.92rem',
                  }}
                >
                  <input
                    type="checkbox"
                    checked={confirmed}
                    onChange={(e) => setConfirmed(e.target.checked)}
                    disabled={submitting}
                    style={{ marginTop: '0.2rem' }}
                  />
                  <span>
                    I confirm this report reflects my observation, uses an accurate ward/landmark,
                    and will be published as <code>awaiting_review</code>.
                  </span>
                </label>
              </div>

              <button
                type="submit"
                className="ww-btn ww-btn-teal"
                disabled={submitting || !confirmed}
              >
                {submitting ? 'Saving Report...' : 'Confirm & Submit Report'}
              </button>
            </section>
          ) : null}
        </form>
      )}
    </div>
  );
}
