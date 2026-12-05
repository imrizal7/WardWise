import type {
  CitizenIssueFeedItem,
  CreateIssueRequest,
  FeedFilterType,
  FeedItem,
  IssueAnalysisResponse,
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

const RAW_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000';
export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, '');

const ENV_USE_MOCK = String(import.meta.env.VITE_USE_MOCK_API || '').toLowerCase() === 'true';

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

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string; message?: string };
    return data.detail || data.message || `Request failed with status ${response.status}`;
  } catch {
    return `Request failed with status ${response.status}`;
  }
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

  return (await response.json()) as T;
}

function normalizeNoticeExtraction(raw: Partial<NoticeExtraction>): NoticeExtraction {
  return {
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
    keyPoints: Array.isArray(raw.keyPoints) ? raw.keyPoints : [],
    missingFields: Array.isArray(raw.missingFields) ? raw.missingFields : [],
    uncertainties: Array.isArray(raw.uncertainties) ? raw.uncertainties : [],
    sourcePages: Array.isArray(raw.sourcePages) ? raw.sourcePages : [],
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
  const data = await requestJson<FeedItem[] | { items: FeedItem[] }>(`/api/feed${query}`);
  const items = Array.isArray(data) ? data : data.items || [];
  return { items, isMock: false };
}

export async function analyzeNotice(
  file: File,
  sourceUrl?: string
): Promise<{ data: NoticeAnalyzeResponse; isMock: boolean }> {
  if (isMockModeEnabled()) {
    await new Promise((r) => setTimeout(r, 500));
    return { data: buildMockNoticeExtraction(file, sourceUrl), isMock: true };
  }

  const formData = new FormData();
  formData.append('file', file);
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
        fileName: raw.fileName || file.name,
        sourceUrl: raw.sourceUrl ?? (sourceUrl || null),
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
  adminToken = 'demo-admin'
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

  const item = await requestJson<OfficialNoticeFeedItem>('/api/notices/publish', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Role': adminToken,
    },
    body: JSON.stringify(payload),
  });

  return { item, isMock: false };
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

  const data = await requestJson<NoticeQuestionResponse>(
    `/api/notices/${encodeURIComponent(noticeId)}/ask`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ question }),
    }
  );

  return { data, isMock: false };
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

  const formData = new FormData();
  formData.append('description', description);
  formData.append('location', location);
  if (photoFile) {
    formData.append('image', photoFile);
  }

  const data = await requestJson<IssueAnalysisResponse>('/api/issues/analyze', {
    method: 'POST',
    body: formData,
  });

  return { data, isMock: false };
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

  const item = await requestJson<CitizenIssueFeedItem>('/api/issues', {
    method: 'POST',
    body: formData,
  });

  return { item, isMock: false };
}
