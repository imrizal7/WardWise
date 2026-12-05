import type {
  CitizenIssueFeedItem,
  CreateIssueRequest,
  FeedFilterType,
  FeedItem,
  IssueAnalysisResponse,
  IssueCategory,
  NoticeAnalyzeResponse,
  NoticeExtraction,
  NoticePublishRequest,
  NoticeQuestionResponse,
  OfficialNoticeFeedItem,
} from '../types/wardwise';
import {
  buildMockIssueAnalysis,
  buildMockNoticeAnswer,
  buildMockNoticeExtraction,
  INITIAL_MOCK_FEED,
} from './mockData';

const RAW_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000';
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');

const ENV_USE_MOCK = String(import.meta.env.VITE_USE_MOCK_API || '').toLowerCase() === 'true';

const ALLOWED_ISSUE_CATEGORIES = new Set<IssueCategory>([
  'pothole',
  'drainage',
  'waste',
  'streetlight',
  'footpath',
  'water_supply',
  'other',
]);

let mockModeOverride: boolean | null = null;
let mockFeedStore: FeedItem[] = [...INITIAL_MOCK_FEED];

export function isMockModeEnabled(): boolean {
  if (mockModeOverride !== null) {
    return mockModeOverride;
  }
  return ENV_USE_MOCK;
}

export function setMockModeOverride(enabled: boolean | null): void {
  mockModeOverride = enabled;
}

export class ApiError extends Error {
  status?: number;
  isNetworkError: boolean;

  constructor(message: string, status?: number, isNetworkError = false) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNetworkError = isNetworkError;
  }
}

interface FastApiValidationItem {
  loc?: Array<string | number>;
  msg?: string;
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as {
      detail?: string | FastApiValidationItem[];
      message?: string;
      error?: string;
    };

    if (typeof data.detail === 'string' && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const formatted = data.detail
        .map((item) => {
          const field = item.loc && item.loc.length > 0 ? item.loc[item.loc.length - 1] : null;
          return field && item.msg ? `${String(field)}: ${item.msg}` : item.msg;
        })
        .filter(Boolean)
        .join('; ');
      if (formatted) {
        return formatted;
      }
    }
    if (typeof data.message === 'string' && data.message.trim()) {
      return data.message;
    }
    if (typeof data.error === 'string' && data.error.trim()) {
      return data.error;
    }
  } catch {
    // Ignore non-JSON error bodies and fall back to status text
  }

  if (response.status === 401 || response.status === 403) {
    return `Authorization required (${response.status}). Check demo-admin credentials.`;
  }
  if (response.status === 413) {
    return 'Uploaded file is too large for the backend limit.';
  }
  return `Request failed with status ${response.status}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new ApiError(
      `Unable to reach backend at ${API_BASE_URL}. You can switch to Demo/Mock Mode to preview the UI.`,
      undefined,
      true
    );
  }

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status, false);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError('Backend returned an invalid JSON response.', response.status, false);
  }
}

function normalizeNoticeExtraction(raw: Partial<NoticeExtraction> | undefined): NoticeExtraction {
  const safe = raw || {};
  return {
    noticeType: safe.noticeType ?? null,
    title: safe.title ?? null,
    issuingAuthority: safe.issuingAuthority ?? null,
    publishedDate: safe.publishedDate ?? null,
    deadline: safe.deadline ?? null,
    projectName: safe.projectName ?? null,
    location: safe.location ?? null,
    budgetText: safe.budgetText ?? null,
    tenderReference: safe.tenderReference ?? null,
    summaryEn: safe.summaryEn ?? null,
    summaryNe: safe.summaryNe ?? null,
    keyPoints: Array.isArray(safe.keyPoints) ? safe.keyPoints : [],
    missingFields: Array.isArray(safe.missingFields) ? safe.missingFields : [],
    uncertainties: Array.isArray(safe.uncertainties) ? safe.uncertainties : [],
    sourcePages: Array.isArray(safe.sourcePages) ? safe.sourcePages : [],
  };
}

interface BackendFeedPost {
  id: string;
  postType: 'official_source_notice' | 'citizen_issue_report';
  referenceId: string;
  title: string;
  summary: string;
  summaryNe?: string | null;
  category?: string | null;
  issuingAuthority?: string | null;
  sourceUrl?: string | null;
  location?: string | null;
  status: string;
  isAiSummary?: boolean;
  isVerifiedGovernment?: boolean;
  createdAt: string;
  metadata?: Record<string, unknown>;
}

interface BackendNoticeRecord {
  id: string;
  documentId?: string;
  fileName?: string;
  sourceUrl?: string | null;
  noticeType?: string | null;
  title?: string | null;
  issuingAuthority?: string | null;
  publishedDate?: string | null;
  deadline?: string | null;
  projectName?: string | null;
  location?: string | null;
  budgetText?: string | null;
  tenderReference?: string | null;
  summaryEn?: string | null;
  summaryNe?: string | null;
  keyPoints?: string[];
  missingFields?: string[];
  uncertainties?: string[];
  sourcePages?: number[];
  publishedAt?: string;
}

function asStringArray(val: unknown): string[] {
  return Array.isArray(val) ? val.filter((v): v is string => typeof v === 'string') : [];
}

function asNumberArray(val: unknown): number[] {
  return Array.isArray(val) ? val.filter((v): v is number => typeof v === 'number') : [];
}

function resolveApiUrl(pathOrUrl: unknown): string | null {
  if (typeof pathOrUrl !== 'string' || !pathOrUrl.trim()) return null;
  if (/^https?:\/\//i.test(pathOrUrl) || pathOrUrl.startsWith('blob:')) return pathOrUrl;
  return `${API_BASE_URL}${pathOrUrl.startsWith('/') ? '' : '/'}${pathOrUrl}`;
}

function normalizeNoticeRecord(raw: BackendNoticeRecord): OfficialNoticeFeedItem {
  return {
    id: raw.id,
    recordType: 'official_source_notice',
    createdAt: raw.publishedAt || new Date().toISOString(),
    importedAt: raw.publishedAt,
    sourceUrl: raw.sourceUrl || '',
    fileName: raw.fileName,
    aiSummaryLabel: 'AI-Generated Summary',
    extraction: normalizeNoticeExtraction({
      noticeType: raw.noticeType ?? null,
      title: raw.title ?? null,
      issuingAuthority: raw.issuingAuthority ?? null,
      publishedDate: raw.publishedDate ?? null,
      deadline: raw.deadline ?? null,
      projectName: raw.projectName ?? null,
      location: raw.location ?? null,
      budgetText: raw.budgetText ?? null,
      tenderReference: raw.tenderReference ?? null,
      summaryEn: raw.summaryEn ?? null,
      summaryNe: raw.summaryNe ?? null,
      keyPoints: raw.keyPoints,
      missingFields: raw.missingFields,
      uncertainties: raw.uncertainties,
      sourcePages: raw.sourcePages,
    }),
  };
}

function normalizeFeedItem(raw: FeedItem | BackendFeedPost): FeedItem {
  if ('postType' in raw) {
    const meta = raw.metadata || {};
    if (raw.postType === 'official_source_notice') {
      return {
        id: raw.referenceId || raw.id,
        feedPostId: raw.id,
        recordType: 'official_source_notice',
        createdAt: raw.createdAt,
        sourceUrl: raw.sourceUrl || '',
        fileName: typeof meta.fileName === 'string' ? meta.fileName : undefined,
        aiSummaryLabel: raw.isAiSummary ? 'AI-Generated Summary' : 'Notice Summary',
        extraction: normalizeNoticeExtraction({
          noticeType:
            (typeof meta.noticeType === 'string' ? meta.noticeType : raw.category) ?? null,
          title: raw.title ?? null,
          issuingAuthority: raw.issuingAuthority ?? null,
          publishedDate: typeof meta.publishedDate === 'string' ? meta.publishedDate : null,
          deadline: typeof meta.deadline === 'string' ? meta.deadline : null,
          projectName: typeof meta.projectName === 'string' ? meta.projectName : null,
          location: raw.location ?? null,
          budgetText: typeof meta.budgetText === 'string' ? meta.budgetText : null,
          tenderReference: typeof meta.tenderReference === 'string' ? meta.tenderReference : null,
          summaryEn: raw.summary ?? null,
          summaryNe: raw.summaryNe ?? null,
          keyPoints: asStringArray(meta.keyPoints),
          missingFields: asStringArray(meta.missingFields),
          uncertainties: asStringArray(meta.uncertainties),
          sourcePages: asNumberArray(meta.sourcePages),
        }),
      };
    }

    const cat = (raw.category || 'other') as IssueCategory;
    return {
      id: raw.referenceId || raw.id,
      recordType: 'citizen_issue_report',
      createdAt: raw.createdAt,
      status: raw.status || 'awaiting_review',
      category: ALLOWED_ISSUE_CATEGORIES.has(cat) ? cat : 'other',
      description: typeof meta.description === 'string' ? meta.description : raw.summary || '',
      aiSummary: raw.summary || null,
      location:
        raw.location ||
        (typeof meta.locationText === 'string' ? meta.locationText : 'Not specified'),
      ward: typeof meta.ward === 'string' ? meta.ward : null,
      photoUrl: resolveApiUrl(meta.imageUrl),
      citizenLabel: 'Citizen-submitted · Awaiting review',
    };
  }

  if (raw.recordType === 'official_source_notice') {
    return {
      ...raw,
      aiSummaryLabel: raw.aiSummaryLabel || 'AI-Generated Summary',
      extraction: normalizeNoticeExtraction(raw.extraction),
    };
  }
  return {
    ...raw,
    status: raw.status || 'awaiting_review',
    category: ALLOWED_ISSUE_CATEGORIES.has(raw.category) ? raw.category : 'other',
    aiSummary: raw.aiSummary ?? null,
    ward: raw.ward ?? null,
    photoUrl: raw.photoUrl ?? null,
    citizenLabel: raw.citizenLabel || 'Citizen-submitted · Awaiting review',
  };
}

export async function getFeed(params?: {
  type?: FeedFilterType;
  ward?: string;
}): Promise<{ items: FeedItem[]; isMock: boolean }> {
  if (isMockModeEnabled()) {
    let items = [...mockFeedStore];
    if (params?.type && params.type !== 'all') {
      items = items.filter((item) => item.recordType === params.type);
    }
    if (params?.ward && params.ward !== 'all') {
      const wardLower = params.ward.toLowerCase();
      items = items.filter((item) => {
        if (item.recordType === 'official_source_notice') {
          return (item.extraction.location || '').toLowerCase().includes(wardLower);
        }
        return (
          (item.ward || '').toLowerCase().includes(wardLower) ||
          item.location.toLowerCase().includes(wardLower)
        );
      });
    }
    return { items, isMock: true };
  }

  const search = new URLSearchParams();
  if (params?.type && params.type !== 'all') {
    search.set('type', params.type);
  }
  if (params?.ward && params.ward !== 'all') {
    search.set('ward', params.ward);
  }
  const query = search.toString() ? `?${search.toString()}` : '';
  const data = await requestJson<
    Array<FeedItem | BackendFeedPost> | { items: Array<FeedItem | BackendFeedPost> }
  >(`/api/feed${query}`);
  const rawItems = Array.isArray(data) ? data : data.items || [];
  return { items: rawItems.map(normalizeFeedItem), isMock: false };
}

export async function getNoticeById(
  noticeId: string
): Promise<{ item: OfficialNoticeFeedItem; isMock: boolean }> {
  if (isMockModeEnabled()) {
    const found = mockFeedStore.find(
      (item): item is OfficialNoticeFeedItem =>
        item.recordType === 'official_source_notice' && item.id === noticeId
    );
    if (!found) {
      throw new ApiError('Notice not found.', 404, false);
    }
    return { item: found, isMock: true };
  }

  const raw = await requestJson<BackendNoticeRecord>(
    `/api/notices/${encodeURIComponent(noticeId)}`
  );
  return { item: normalizeNoticeRecord(raw), isMock: false };
}

export async function analyzeNotice(
  file: File,
  sourceUrl?: string,
  language = 'both'
): Promise<{ data: NoticeAnalyzeResponse; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 500));
    return { data: buildMockNoticeExtraction(file, sourceUrl), isMock: true };
  }

  // Do NOT set Content-Type manually; browser sets multipart/form-data boundary
  const formData = new FormData();
  formData.append('file', file);
  formData.append('language', language);
  if (sourceUrl && sourceUrl.trim()) {
    formData.append('sourceUrl', sourceUrl.trim());
  }

  const raw = await requestJson<NoticeAnalyzeResponse | NoticeExtraction>('/api/notices/analyze', {
    method: 'POST',
    body: formData,
  });

  if ('extraction' in raw) {
    return {
      data: {
        draftId: raw.draftId,
        documentId: raw.documentId,
        fileName: raw.fileName || file.name,
        mimeType: raw.mimeType,
        pageCount: raw.pageCount,
        sourceUrl: raw.sourceUrl ?? (sourceUrl || null),
        language: raw.language,
        status: raw.status,
        extractionMethod: raw.extractionMethod,
        detectedLanguages: Array.isArray(raw.detectedLanguages) ? raw.detectedLanguages : [],
        extractionWarnings: Array.isArray(raw.extractionWarnings) ? raw.extractionWarnings : [],
        extraction: normalizeNoticeExtraction(raw.extraction),
      },
      isMock: false,
    };
  }

  return {
    data: {
      fileName: file.name,
      sourceUrl: sourceUrl || null,
      extraction: normalizeNoticeExtraction(raw),
    },
    isMock: false,
  };
}

export async function publishNotice(
  payload: NoticePublishRequest,
  adminToken = ''
): Promise<{ item: OfficialNoticeFeedItem; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 350));
    const created: OfficialNoticeFeedItem = {
      id: `demo-notice-${Date.now()}`,
      recordType: 'official_source_notice',
      createdAt: new Date().toISOString(),
      importedAt: new Date().toISOString(),
      sourceUrl: payload.sourceUrl,
      fileName: payload.fileName,
      aiSummaryLabel: 'Demo Mock Summary (Reviewed in UI)',
      extraction: payload.extraction,
    };
    mockFeedStore = [created, ...mockFeedStore];
    return { item: created, isMock: true };
  }

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (adminToken.trim()) {
    headers['X-Demo-Admin-Token'] = adminToken.trim();
  }

  const raw = await requestJson<
    BackendNoticeRecord | { item?: BackendNoticeRecord; notice?: BackendNoticeRecord }
  >('/api/notices/publish', {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
  });

  const record =
    'notice' in raw && raw.notice
      ? raw.notice
      : 'item' in raw && raw.item
        ? raw.item
        : (raw as BackendNoticeRecord);
  return { item: normalizeNoticeRecord(record), isMock: false };
}

export async function askNoticeQuestion(
  noticeId: string,
  question: string
): Promise<{ data: NoticeQuestionResponse; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 400));
    return {
      data: buildMockNoticeAnswer(noticeId, question, mockFeedStore),
      isMock: true,
    };
  }

  const raw = await requestJson<Partial<NoticeQuestionResponse>>(
    `/api/notices/${encodeURIComponent(noticeId)}/ask`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question }),
    }
  );

  return {
    data: {
      answer: raw.answer || 'The source document does not specify this.',
      cannotAnswer: Boolean(raw.cannotAnswer),
      evidence: Array.isArray(raw.evidence) ? raw.evidence : [],
    },
    isMock: false,
  };
}

export async function analyzeIssue(
  description: string,
  location: string,
  photoFile?: File | null
): Promise<{ data: IssueAnalysisResponse; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 450));
    return { data: buildMockIssueAnalysis(description, location), isMock: true };
  }

  // Do NOT set Content-Type manually; browser sets multipart/form-data boundary
  const formData = new FormData();
  formData.append('description', description);
  formData.append('location', location);
  if (photoFile) {
    formData.append('image', photoFile);
  }

  const raw = await requestJson<Partial<IssueAnalysisResponse>>('/api/issues/analyze', {
    method: 'POST',
    body: formData,
  });

  const category =
    raw.category && ALLOWED_ISSUE_CATEGORIES.has(raw.category) ? raw.category : 'other';

  return {
    data: {
      category,
      summary: raw.summary || '',
      missingDetails: Array.isArray(raw.missingDetails) ? raw.missingDetails : [],
      confidence: raw.confidence || 'medium',
      caveats: Array.isArray(raw.caveats) ? raw.caveats : [],
      imageRef: raw.imageRef ?? null,
      observations: Array.isArray(raw.observations) ? raw.observations : [],
      possibleImpact: raw.possibleImpact ?? null,
      complaintDraftEn: raw.complaintDraftEn ?? null,
      complaintDraftNe: raw.complaintDraftNe ?? null,
    },
    isMock: false,
  };
}

export async function createIssue(
  payload: CreateIssueRequest
): Promise<{ item: CitizenIssueFeedItem; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 350));
    const created: CitizenIssueFeedItem = {
      id: `demo-issue-${Date.now()}`,
      recordType: 'citizen_issue_report',
      createdAt: new Date().toISOString(),
      status: 'awaiting_review',
      category: payload.category,
      description: payload.description,
      aiSummary: payload.aiSummary || null,
      location: payload.location,
      ward: payload.ward || null,
      photoUrl: payload.photoFile ? URL.createObjectURL(payload.photoFile) : null,
      citizenLabel: 'Citizen-submitted · Awaiting review',
    };
    mockFeedStore = [created, ...mockFeedStore];
    return { item: created, isMock: true };
  }

  // Do NOT set Content-Type manually; browser sets multipart/form-data boundary
  const formData = new FormData();
  formData.append('description', payload.description);
  formData.append('location', payload.location);
  formData.append('category', payload.category);
  formData.append('confirmedByCitizen', String(payload.confirmedByCitizen));
  if (payload.ward) {
    formData.append('ward', payload.ward);
  }
  if (payload.aiSummary) {
    formData.append('aiSummary', payload.aiSummary);
  }
  if (payload.photoFile) {
    formData.append('image', payload.photoFile);
  }

  const raw = await requestJson<
    CitizenIssueFeedItem | BackendFeedPost | { item: CitizenIssueFeedItem | BackendFeedPost }
  >('/api/issues', {
    method: 'POST',
    body: formData,
  });

  const item = 'item' in raw ? raw.item : raw;
  return { item: normalizeFeedItem(item) as CitizenIssueFeedItem, isMock: false };
}
