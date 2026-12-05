export type IssueCategory =
  | 'pothole'
  | 'drainage'
  | 'waste'
  | 'streetlight'
  | 'footpath'
  | 'water_supply'
  | 'other';

export const ISSUE_CATEGORY_LABELS: Record<IssueCategory, string> = {
  pothole: 'Pothole',
  drainage: 'Drainage',
  waste: 'Waste',
  streetlight: 'Streetlight',
  footpath: 'Footpath',
  water_supply: 'Water supply',
  other: 'Other',
};

export interface NoticeExtraction {
  noticeType: string | null;
  title: string | null;
  issuingAuthority: string | null;
  publishedDate: string | null;
  deadline: string | null;
  projectName: string | null;
  location: string | null;
  budgetText: string | null;
  tenderReference: string | null;
  summaryEn: string | null;
  summaryNe: string | null;
  keyPoints: string[];
  missingFields: string[];
  uncertainties: string[];
  sourcePages: number[];
}

export interface NoticeAnalyzeResponse {
  draftId?: string;
  documentId?: string;
  fileName?: string;
  mimeType?: string;
  pageCount?: number;
  sourceUrl?: string | null;
  language?: string;
  status?: string;
  extractionMethod?: string | null;
  detectedLanguages?: string[];
  extractionWarnings?: string[];
  extraction: NoticeExtraction;
}

export interface NoticePublishRequest {
  draftId?: string;
  sourceUrl: string;
  fileName?: string;
  extraction: NoticeExtraction;
}

export interface NoticeEvidence {
  page: number | null;
  section?: string | null;
  quote: string;
}

export interface NoticeQuestionResponse {
  answer: string;
  cannotAnswer: boolean;
  evidence: NoticeEvidence[];
}

export type ConfidenceLevel = 'low' | 'medium' | 'high';

export interface IssueAnalysisResponse {
  category: IssueCategory;
  summary: string;
  missingDetails: string[];
  confidence: ConfidenceLevel;
  caveats: string[];
  imageRef?: string | null;
  observations?: string[];
  possibleImpact?: string | null;
  complaintDraftEn?: string | null;
  complaintDraftNe?: string | null;
}

export interface CreateIssueRequest {
  description: string;
  location: string;
  ward?: string;
  category: IssueCategory;
  aiSummary?: string;
  photoFile?: File | null;
  confirmedByCitizen: boolean;
}

export interface OfficialNoticeFeedItem {
  id: string;
  feedPostId?: string;
  recordType: 'official_source_notice';
  createdAt: string;
  importedAt?: string;
  sourceUrl: string;
  fileName?: string;
  aiSummaryLabel: string;
  extraction: NoticeExtraction;
}

export interface CitizenIssueFeedItem {
  id: string;
  recordType: 'citizen_issue_report';
  createdAt: string;
  status: 'awaiting_review' | string;
  category: IssueCategory;
  description: string;
  aiSummary: string | null;
  location: string;
  ward: string | null;
  photoUrl: string | null;
  citizenLabel: string;
}

export type FeedItem = OfficialNoticeFeedItem | CitizenIssueFeedItem;

export type FeedFilterType = 'all' | 'official_source_notice' | 'citizen_issue_report';
