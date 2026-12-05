# WardWise API & Integration Contracts

Base URL (local dev): `http://localhost:8000`  
Interactive OpenAPI docs: `http://localhost:8000/docs`

---

## 1. Member 2 Integration Contract (Gemini AI Services)

Member 2 owns `backend/app/services/gemini/`.  
The backend bridge (`backend/app/services/ai_client.py`) imports from `app.services.gemini.gemini_service` (or `notice_analysis`, `notice_qa`, `issue_classification`) and supports both `snake_case` and `camelCase` function names, sync or async:

1. **`analyze_notice(document_text: str, language: str = "en") -> dict | BaseModel`** (or `analyzeNotice`)
   - Input: page-annotated extracted PDF text (`[Page 1]\n...`) and target language (`"en"` / `"ne"`).
   - Expected return keys:
     `noticeType`, `title`, `issuingAuthority`, `publishedDate`, `deadline`, `projectName`, `location`, `budgetText`, `tenderReference`, `summaryEn`, `summaryNe`, `keyPoints`, `missingFields`, `uncertainties`, `sourcePages`.

2. **`answer_notice_question(document_text: str, question: str) -> dict | BaseModel`** (or `answerNoticeQuestion`)
   - Input: page-annotated extracted text of the **selected notice only**, and citizen question.
   - Expected return keys:
     `answer` (str), `cannotAnswer` (bool), `evidence` (`[{ "page": int | null, "quote": str }]`).

3. **`classify_issue(description: str, image: bytes | None = None) -> dict | BaseModel`** (or `classifyIssue`)
   - Input: citizen description and optional raw image bytes.
   - Expected return keys:
     `category` (`pothole | drainage | waste | streetlight | footpath | water_supply | other`), `summary`, `missingDetails`, `confidence` (`low | medium | high`), `caveats`.

---

## 2. Member 1 Integration Contract (REST Endpoints)

### Health Check
- `GET /health` → `200 OK`
  ```json
  { "status": "ok", "service": "wardwise-backend", "storageBackend": "sqlite" }
  ```

### 1. Analyze Notice PDF (Draft Only)
- `POST /api/notices/analyze`
- Content-Type: `multipart/form-data`
- Fields:
  - `file` (required): `.pdf` file (max `MAX_PDF_SIZE_MB`, default 10 MB)
  - `language` (optional): string, default `"en"`
  - `sourceUrl` (optional): `http://` or `https://` metadata URL (never crawled)
- Response `200 OK`:
  ```json
  {
    "draftId": "doc_...",
    "documentId": "doc_...",
    "fileName": "notice.pdf",
    "pageCount": 2,
    "sourceUrl": "https://example.gov.np/notice.pdf",
    "language": "en",
    "status": "draft_for_review",
    "extraction": {
      "noticeType": "tender",
      "title": "...",
      "issuingAuthority": "...",
      "publishedDate": null,
      "deadline": null,
      "projectName": "...",
      "location": null,
      "budgetText": null,
      "tenderReference": null,
      "summaryEn": "...",
      "summaryNe": "...",
      "keyPoints": [],
      "missingFields": [],
      "uncertainties": [],
      "sourcePages": [1, 2]
    }
  }
  ```
- Errors: `400` invalid file/signature, `413` too large, `422` scanned/unreadable PDF or invalid `sourceUrl`, `502` Gemini error, `503` AI service unavailable.

### 2. Publish Reviewed Notice (Demo Admin Only)
- `POST /api/notices/publish`
- Headers: `X-Admin-Role: demo-admin` OR `X-Demo-Admin-Token: <DEMO_ADMIN_TOKEN>` (or `Authorization: Bearer <token>`)
  - *Note: Demo-only prototype authorization; not a verified government account.*
- Body (`application/json`):
  - Accepts Member 1's nested payload `{ "draftId": "doc_...", "sourceUrl": "...", "fileName": "...", "extraction": { ... } }` OR flat fields (`documentId`, `noticeType`, `title`, `summaryEn`, plus optional reviewed fields).
- Response `201 Created`:
  ```json
  {
    "item": { "id": "notice_...", "isVerifiedGovernment": false, "isAiSummary": true, "..." : "..." },
    "notice": { "id": "notice_...", "isVerifiedGovernment": false, "isAiSummary": true, "..." : "..." },
    "feedPostId": "post_...",
    "status": "published"
  }
  ```
- Errors: `401` missing token, `403` invalid token, `404` `documentId` not found.

### 3. Get Notice Detail
- `GET /api/notices/{id}`
- Response `200 OK`: `NoticeRecord` JSON.

### 4. Community Feed
- `GET /api/feed`
- Query params:
  - `type` (preferred frontend param): `all` | `notices` | `notice` | `official_source_notice` | `citizen_reports` | `citizen_report` | `issues` | `issue` | `citizen_issue_report` (invalid values return `422`)
  - `ward`: optional ward filter string (case-insensitive match against `metadata.ward` and `location`, e.g. `Ward 4` or `4`)
  - `filter` (backward-compatible alias): `all` | `notices` | `citizen_reports`
  - `postType` (backward-compatible enum): `official_source_notice` | `citizen_issue_report`
  - `limit`: integer `1..100` (default `50`)
  - **Precedence:** `type` > `filter` > `postType`. Multiple filters (`type` + `ward`) combine with `AND`.
- Response `200 OK`:
  ```json
  {
    "items": [
      {
        "id": "post_...",
        "postType": "official_source_notice",
        "referenceId": "notice_...",
        "title": "Ward 4 Drainage Upgrade Tender",
        "summary": "Invitation for bids to upgrade roadside drainage in Ward 4.",
        "summaryNe": "वडा ४ मा ढल स्तरोन्नति सूचना।",
        "category": "tender",
        "issuingAuthority": "Kathmandu Metropolitan City Ward 4",
        "sourceUrl": "https://example.gov.np/notice.pdf",
        "location": "Ward 4, Kathmandu",
        "status": "published",
        "isAiSummary": true,
        "isVerifiedGovernment": false,
        "createdAt": "2026-12-05T07:50:00+00:00",
        "metadata": {
          "noticeType": "tender",
          "publishedDate": "2026-12-01",
          "deadline": "2026-12-20",
          "projectName": "Ward 4 Drainage Upgrade",
          "sourcePages": [1, 2],
          "fileName": "notice.pdf",
          "pageCount": 2,
          "publishedByRole": "demo_admin"
        }
      }
    ],
    "total": 1,
    "postTypeFilter": null,
    "filter": "all",
    "wardFilter": null
  }
  ```

#### `FeedPost` Field Definitions
- `id` (`string`): Feed post ID (`post_...`).
- `postType` (`"official_source_notice" | "citizen_issue_report"`): Origin type.
- `referenceId` (`string`): Linked `notices.id` or `issue_reports.id`.
- `title` (`string`): Display title.
- `summary` (`string`): English/primary summary.
- `summaryNe` (`string | null`): Nepali summary (notices only).
- `category` (`string | null`): Notice type or issue category.
- `issuingAuthority` (`string | null`): Notice issuing authority.
- `sourceUrl` (`string | null`): Preserved source URL metadata.
- `location` (`string | null`): Ward/landmark/location text.
- `status` (`string`): `"published"` for notices; `"awaiting_review"` for citizen issues.
- `isAiSummary` (`boolean`): `true` for AI-summarized notices; `false` for citizen reports.
- `isVerifiedGovernment` (`boolean`): Always `false` in prototype/demo mode.
- `createdAt` (`string`): ISO-8601 UTC timestamp.
- `metadata` (`object`): Notice extras (`noticeType`, `deadline`, `sourcePages`, etc.) or citizen issue extras (`description`, `ward`, `landmark`, `locationText`, `hasImage`, `imageRef`, `disclaimer`).

### 5. Notice-Grounded Q&A
- `POST /api/notices/{id}/ask`
- Body (`application/json`): `{ "question": "What is the submission deadline?" }`
- Response `200 OK`:
  ```json
  {
    "noticeId": "notice_...",
    "question": "What is the submission deadline?",
    "answer": "...",
    "cannotAnswer": false,
    "evidence": [{ "page": 2, "quote": "..." }]
  }
  ```

### 6. Analyze Citizen Issue (No Report Created)
- `POST /api/issues/analyze`
- Content-Type: `multipart/form-data`
- Fields: `description` (required, 5–2000 chars), `location` (optional), `image` (optional `.jpg`, `.jpeg`, `.png`, `.webp`, max 5 MB)
- Response `200 OK`:
  ```json
  {
    "category": "pothole",
    "summary": "...",
    "missingDetails": [],
    "confidence": "medium",
    "caveats": [],
    "imageRef": "img_..."
  }
  ```

### 7. Submit Citizen-Confirmed Issue Report
- `POST /api/issues`
- Supports `multipart/form-data` (`description`, `location`, `category`, `confirmedByCitizen`, optional `ward`, optional `aiSummary`, optional `image`) AND `application/json` (`description`, `category`, `summary`, `ward`, `landmark`, `locationText`, `imageRef`, `citizenConfirmed`).
- Response `201 Created`:
  ```json
  {
    "item": {
      "id": "post_...",
      "postType": "citizen_issue_report",
      "referenceId": "issue_...",
      "title": "Pothole report (Ward 4)",
      "summary": "Road pothole reported near Ward 4 chowk",
      "summaryNe": null,
      "category": "pothole",
      "issuingAuthority": null,
      "sourceUrl": null,
      "location": "Ward 4, Main Chowk, Kathmandu",
      "status": "awaiting_review",
      "isAiSummary": false,
      "isVerifiedGovernment": false,
      "createdAt": "2026-12-05T07:50:00+00:00",
      "metadata": {
        "description": "Large pothole near Ward 4 chowk",
        "ward": "Ward 4",
        "landmark": "Main Chowk",
        "locationText": "Kathmandu",
        "hasImage": true,
        "imageRef": "img_...",
        "disclaimer": "Citizen-submitted prototype report awaiting review. Not an official municipal submission."
      }
    },
    "report": {
      "id": "issue_...",
      "category": "pothole",
      "summary": "Road pothole reported near Ward 4 chowk",
      "description": "Large pothole near Ward 4 chowk",
      "ward": "Ward 4",
      "landmark": "Main Chowk",
      "locationText": "Kathmandu",
      "hasImage": true,
      "status": "awaiting_review",
      "disclaimer": "Citizen-submitted prototype report awaiting review. Not an official municipal submission.",
      "createdAt": "2026-12-05T07:50:00+00:00"
    },
    "feedPostId": "post_..."
  }
  ```
