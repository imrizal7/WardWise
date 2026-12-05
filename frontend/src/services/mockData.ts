import type {
  FeedItem,
  IssueAnalysisResponse,
  IssueCategory,
  NoticeAnalyzeResponse,
  NoticeQuestionResponse,
} from '../types/wardwise';

export const INITIAL_MOCK_FEED: FeedItem[] = [
  {
    id: 'demo-notice-1',
    recordType: 'official_source_notice',
    createdAt: '2026-12-03T09:30:00Z',
    importedAt: '2026-12-03T09:30:00Z',
    sourceUrl: 'https://example.org/notices/ward-10-drainage-maintenance-sample.pdf',
    fileName: 'ward-10-drainage-maintenance-sample.pdf',
    aiSummaryLabel: 'Demo Mock Summary (Not live Gemini output)',
    extraction: {
      noticeType: 'public_notice',
      title: 'Sample Ward 10 Monsoon Drainage Maintenance Notice',
      issuingAuthority: 'Sample Ward Office (Demo Data)',
      publishedDate: '2026-12-01',
      deadline: '2026-12-15',
      projectName: 'Ward 10 Stormwater Drain Clearing',
      location: 'Ward 10, Main Chowk to East Culvert',
      budgetText: null,
      tenderReference: null,
      summaryEn:
        'Sample demonstration notice describing scheduled clearing of roadside stormwater drains in Ward 10 prior to seasonal rains. Residents are asked to keep drain covers accessible during work hours.',
      summaryNe:
        'वडा १० को मुख्य चोकदेखि पूर्वी कल्भर्टसम्मको ढल सफाइ सम्बन्धी नमुना सूचना। काम हुने समयमा ढलको ढक्कन खुला राख्न अनुरोध गरिएको छ।',
      keyPoints: [
        'Scheduled maintenance window: December 5 to December 15, 2026',
        'Affected corridor: Ward 10 Main Chowk to East Culvert',
        'Contact desk listed on page 2 for accessibility requests',
      ],
      missingFields: ['budgetText', 'tenderReference'],
      uncertainties: ['Exact daily start time is not specified in the sample document'],
      sourcePages: [1, 2],
    },
  },
  {
    id: 'demo-notice-2',
    recordType: 'official_source_notice',
    createdAt: '2026-12-02T14:15:00Z',
    importedAt: '2026-12-02T14:15:00Z',
    sourceUrl: 'https://example.org/notices/ward-4-footpath-tender-sample.pdf',
    fileName: 'ward-4-footpath-tender-sample.pdf',
    aiSummaryLabel: 'Demo Mock Summary (Not live Gemini output)',
    extraction: {
      noticeType: 'tender',
      title: 'Sample Footpath & Curb Repair Invitation for Bids',
      issuingAuthority: 'Sample Municipal Infrastructure Unit (Demo Data)',
      publishedDate: '2026-11-28',
      deadline: '2026-12-20',
      projectName: 'Ward 4 Pedestrian Footpath Rehabilitation',
      location: 'Ward 4, School Marg',
      budgetText: 'NPR 1,850,000 (Estimated Cost)',
      tenderReference: 'DEMO-IFB-2026-04',
      summaryEn:
        'Sample invitation for sealed bids covering 420 meters of pedestrian footpath and curbstone repair along School Marg in Ward 4.',
      summaryNe:
        'वडा ४ को स्कुल मार्गमा ४२० मिटर पैदल मार्ग र कर्ब मर्मतका लागि नमुना बोलपत्र आह्वान सूचना।',
      keyPoints: [
        'Estimated cost: NPR 1,850,000 (not final contract amount)',
        'Bid submission deadline: December 20, 2026',
        'Scope covers 420m footpath paving and tactile tiles',
      ],
      missingFields: [],
      uncertainties: [],
      sourcePages: [1, 2, 3],
    },
  },
  {
    id: 'demo-issue-1',
    recordType: 'citizen_issue_report',
    createdAt: '2026-12-04T07:45:00Z',
    status: 'awaiting_review',
    category: 'drainage',
    description:
      'Stormwater grate near the Ward 10 vegetable market entrance is clogged with silt and plastic debris, causing water pooling after light rain.',
    aiSummary: 'Citizen-reported blocked roadside drainage grate near Ward 10 vegetable market.',
    location: 'Ward 10, near Vegetable Market Entrance',
    ward: 'Ward 10',
    photoUrl: null,
    citizenLabel: 'Citizen-submitted · Awaiting review',
  },
  {
    id: 'demo-issue-2',
    recordType: 'citizen_issue_report',
    createdAt: '2026-12-03T18:20:00Z',
    status: 'awaiting_review',
    category: 'streetlight',
    description:
      'Two consecutive LED streetlights at the Ward 4 School Marg turning have been unlit for four nights.',
    aiSummary: 'Citizen-reported non-functioning streetlights along Ward 4 School Marg turning.',
    location: 'Ward 4, School Marg Turning',
    ward: 'Ward 4',
    photoUrl: null,
    citizenLabel: 'Citizen-submitted · Awaiting review',
  },
];

export function buildMockNoticeExtraction(
  file: File,
  sourceUrl?: string
): NoticeAnalyzeResponse {
  return {
    draftId: `mock-draft-${Date.now()}`,
    fileName: file.name,
    sourceUrl: sourceUrl || null,
    extraction: {
      noticeType: 'public_notice',
      title: `Demo Extraction: ${file.name.replace(/\.pdf$/i, '')}`,
      issuingAuthority: null,
      publishedDate: null,
      deadline: null,
      projectName: 'Sample Local Infrastructure Notice',
      location: 'Ward 10',
      budgetText: null,
      tenderReference: null,
      summaryEn:
        'Mock mode preview: Backend /api/notices/analyze is not connected. Connect Member 3 backend to run real PDF text extraction and Gemini analysis.',
      summaryNe:
        'नमुना पूर्वावलोकन: वास्तविक जेमिनी विश्लेषणका लागि ब्याकएन्ड जडान गर्नुहोस्।',
      keyPoints: [
        `Selected file: ${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB)`,
        'Mock adapter left unverified fields as null rather than guessing',
      ],
      missingFields: [
        'issuingAuthority',
        'publishedDate',
        'deadline',
        'budgetText',
        'tenderReference',
      ],
      uncertainties: ['Mock mode active — not generated by Gemini AI'],
      sourcePages: [1],
    },
  };
}

export function buildMockNoticeAnswer(
  noticeId: string,
  question: string,
  feed: FeedItem[]
): NoticeQuestionResponse {
  const notice = feed.find(
    (item) => item.recordType === 'official_source_notice' && item.id === noticeId
  );

  const lower = question.toLowerCase();
  if (!notice || notice.recordType !== 'official_source_notice') {
    return {
      answer: 'The source document does not specify this.',
      cannotAnswer: true,
      evidence: [],
    };
  }

  if (lower.includes('deadline') || lower.includes('last date')) {
    if (notice.extraction.deadline) {
      return {
        answer: `[Mock Mode] The notice lists a deadline of ${notice.extraction.deadline}.`,
        cannotAnswer: false,
        evidence: [
          {
            page: notice.extraction.sourcePages[0] ?? 1,
            quote: `Deadline recorded in notice: ${notice.extraction.deadline}`,
          },
        ],
      };
    }
    return {
      answer: 'The source document does not specify this.',
      cannotAnswer: true,
      evidence: [],
    };
  }

  if (lower.includes('budget') || lower.includes('cost') || lower.includes('amount')) {
    if (notice.extraction.budgetText) {
      return {
        answer: `[Mock Mode] The notice mentions: ${notice.extraction.budgetText}.`,
        cannotAnswer: false,
        evidence: [
          {
            page: notice.extraction.sourcePages[0] ?? 1,
            quote: notice.extraction.budgetText,
          },
        ],
      };
    }
    return {
      answer: 'The source document does not specify this.',
      cannotAnswer: true,
      evidence: [],
    };
  }

  if (lower.includes('location') || lower.includes('where') || lower.includes('ward')) {
    if (notice.extraction.location) {
      return {
        answer: `[Mock Mode] The notice applies to ${notice.extraction.location}.`,
        cannotAnswer: false,
        evidence: [
          {
            page: 1,
            quote: notice.extraction.location,
          },
        ],
      };
    }
  }

  return {
    answer:
      'The source document does not specify this. (Mock mode active — connect backend for live Gemini Q&A.)',
    cannotAnswer: true,
    evidence: [],
  };
}

export function buildMockIssueAnalysis(
  description: string,
  location: string
): IssueAnalysisResponse {
  const text = `${description} ${location}`.toLowerCase();
  let category: IssueCategory = 'other';

  if (text.includes('pothole') || text.includes('road') || text.includes('crack')) {
    category = 'pothole';
  } else if (text.includes('drain') || text.includes('clog') || text.includes('flood')) {
    category = 'drainage';
  } else if (text.includes('waste') || text.includes('garbage') || text.includes('trash')) {
    category = 'waste';
  } else if (text.includes('light') || text.includes('lamp') || text.includes('dark')) {
    category = 'streetlight';
  } else if (text.includes('footpath') || text.includes('sidewalk') || text.includes('pavement')) {
    category = 'footpath';
  } else if (text.includes('water') || text.includes('pipe') || text.includes('leak')) {
    category = 'water_supply';
  }

  const missingDetails: string[] = [];
  if (description.trim().length < 25) {
    missingDetails.push('Add more detail about the visible extent or duration of the issue.');
  }
  if (!/ward\s*\d+/i.test(location)) {
    missingDetails.push('Specify a ward number if known.');
  }

  return {
    category,
    summary: `[Mock Mode] Citizen-reported ${category.replace('_', ' ')} concern near ${location || 'unspecified location'}.`,
    missingDetails,
    confidence: 'medium',
    caveats: [
      'Mock mode preview — not generated by Gemini AI.',
      'AI suggestion requires citizen confirmation before saving.',
    ],
  };
}
