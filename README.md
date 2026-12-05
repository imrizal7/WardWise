WARDWISE
Your Ward. Your Projects. Your Voice.
AI-powered local civic intelligence platform

WardWise makes public civic information easier to understand and gives residents a simple way to participate.
Team rule: This is the shared source of truth for all three members. Confirm the exact GDG starter, frameworks and integration requirements with a mentor. If a mandatory starter is provided, adapt this plan to it rather than replacing it.

1. Product overview
WardWise connects two information flows:
1. Government information → citizens: Turn supported public notices into readable, source-linked community posts. Citizens can ask questions about the original document.
2. Citizens → community: Residents can submit local issue reports—such as potholes, blocked drainage, waste accumulation and broken streetlights—with a description, photo and user-provided location.
WardWise is an independent prototype. It does not replace Hello Sarkar, Nepal e-GP or municipal systems, and it does not claim official government integration.
2. Today's MVP
Build three working workflows:
Workflow	User action	WardWise response
Notice intelligence	Demo admin uploads a public notice PDF or supplies a supported URL	Gemini extracts structured information; admin reviews it; WardWise publishes a source-linked AI summary
Notice-grounded Q&A	Citizen asks a question about a specific notice	Gemini answers from that notice, with page/section evidence where available, or says the source does not specify
Citizen issue reporting	Citizen submits a photo, description and ward/landmark	Gemini suggests a category; citizen confirms; report is saved as awaiting_review


In scope: community feed, PDF upload, notice analysis, review/publish, source-linked notice detail, selected-document Q&A, issue reporting, basic persistence and loading/error states.

Not in today's MVP: crawling every government site, automatic Hello Sarkar submission, full tender/progress management, field-worker dispatch, repair verification, complex social-network features, multi-document vector RAG unless the mentor/starter requires it.

Do not present roadmap features as implemented.
3. GDG requirements have priority
Follow the official event instructions and mentor guidance first.
- Use Google AI Studio and/or Antigravity as required by the event.
- Gemini API must perform real work in the prototype; static mock responses do not count as Gemini integration.
- If GDG supplies a mandatory starter or integration point, use it.
- Use Google technologies where they genuinely help (Gemini, Firebase, Cloud Run, ADK, etc.).
- Confirm the currently supported Gemini model ID in the live event guide and your API project. Do not copy a model ID from an old tutorial.
- One designated team representative should submit the team's MLH entry if the challenge rules require one team submission.
Official references:
- GDG event: https://gdg.community.dev/events/details/google-gdg-kathmandu-presents-agents-of-change-buildathon/
- GDG event guide: https://gdg-kathmandu.github.io/devfest-nepal-2026-website/?view=guide
- Gemini API docs: https://ai.google.dev/gemini-api/docs
4. Proposed stack
This is the proposed independent-project stack only if the mentor confirms that a separate project is permitted. Adapt it to any required GDG starter.
Layer	Proposed choice	Purpose
Frontend	React + TypeScript + Vite	Feed, notice pages and forms
Backend	Python + FastAPI	APIs, validation and orchestration
AI	Google Gemini API	Notice extraction, grounded Q&A and issue classification
Database	Firebase Firestore	Notices, feed records, questions and reports
File storage	Firebase Storage	Original PDFs and issue photos
Hosting	Firebase Hosting / Google Cloud Run	Deployment, subject to event guidance


AgentForge decision
Repository reviewed: https://github.com/sushantroy404/AgentForge

Reuse document parsing, chunking, retrieval and grounding ideas selectively if useful. Do not fork the complete chatbot-builder application. Its local Ollama-oriented chatbot architecture does not replace WardWise's feed-first product or the required Gemini path.

For today's MVP, use Gemini's document understanding or page-aware extracted text for one selected notice. Add multi-document RAG/vector search only when WardWise needs to search across many notices.
5. Team roles and file ownership
Member 1 — Frontend and UX
Primary ownership: frontend/
- Community feed and filters.
- Notice import/review screen.
- Notice detail page and Q&A interface.
- Citizen issue report form.
- Responsive UI, validation and loading/error states.
- Connect UI to Member 3's API client.
Deliverable: navigable frontend for all three MVP workflows.
Member 2 — Gemini AI and document intelligence
Primary ownership: backend/app/services/gemini/, tests/ai/

Implement:
- analyze_notice(document_text, language)
- answer_notice_question(document_text, question)
- classify_issue(description, image_or_reference)
Also own structured output validation, grounded answers, uncertainty handling, prompt-injection resistance and mocked tests.

Deliverable: three tested Gemini service functions with documented contracts.
Member 3 — Backend, persistence and integration
Primary ownership: API routes, document processing, schemas, repositories, configuration and storage.
- PDF upload validation and text extraction with page references.
- API endpoints and request/response validation.
- Firestore/storage integration if approved.
- Secure backend-to-Gemini calls using Member 2's functions.
- Feed persistence/retrieval.
- Admin review/publish workflow.
- Environment configuration and deployment.
Deliverable: working APIs connecting frontend, Gemini and persistence.
Shared ownership
Coordinate changes to docs/api-contracts.md, shared schemas, environment variable names, README and demo behaviour. Never silently rename a field or endpoint.
6. Proposed directory structure
Only create/adopt this if an event starter does not prescribe another structure.
wardwise/
├── README.md
├── .gitignore
├── .env.example
├── frontend/                         # Member 1
│   ├── package.json
│   ├── public/
│   └── src/
│       ├── app/
│       ├── components/
│       │   ├── layout/
│       │   ├── cards/
│       │   ├── forms/
│       │   └── common/
│       ├── features/
│       │   ├── feed/
│       │   ├── notices/
│       │   ├── questions/
│       │   └── issues/
│       ├── services/api.ts
│       ├── types/
│       └── styles/
├── backend/                          # Members 2 and 3
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── api/routes/
│       │   ├── notices.py
│       │   ├── feed.py
│       │   ├── questions.py
│       │   └── issues.py
│       ├── services/
│       │   ├── gemini/               # Member 2
│       │   │   ├── gemini_service.py
│       │   │   ├── notice_analysis.py
│       │   │   ├── notice_qa.py
│       │   │   └── issue_classification.py
│       │   ├── documents/            # Member 3
│       │   │   └── pdf_parser.py
│       │   └── feed/
│       │       └── feed_service.py
│       ├── schemas/
│       ├── repositories/
│       └── core/
│           ├── config.py
│           └── security.py
├── docs/
│   ├── system-architecture.md
│   └── api-contracts.md
└── tests/
    ├── ai/
    └── api/
7. Shared data contracts
All members must use the same names and types. Agree before parallel coding.
A. Notice extraction response
{
  "noticeType": "tender",
  "title": "Road Construction Tender",
  "issuingAuthority": "Sample Municipality",
  "publishedDate": null,
  "deadline": null,
  "projectName": "Road Construction",
  "location": null,
  "budgetText": null,
  "tenderReference": null,
  "summaryEn": "Summary in English",
  "summaryNe": "नेपालीमा सारांश",
  "keyPoints": [],
  "missingFields": [],
  "uncertainties": [],
  "sourcePages": []
}
This is a schema example, not real government data. Missing information must remain null or an empty array; never guess.
B. Notice Q&A response
{
  "answer": "The notice states the submission deadline on page 2.",
  "cannotAnswer": false,
  "evidence": [
    {
      "page": 2,
      "quote": "Relevant source text from the notice"
    }
  ]
}
If the document does not contain the answer, set cannotAnswer to true.
C. Citizen issue analysis response
{
  "category": "drainage",
  "summary": "Possible blocked roadside drainage",
  "missingDetails": [],
  "confidence": "medium",
  "caveats": []
}
Allowed categories: pothole, drainage, waste, streetlight, footpath, water_supply, other.

AI must not guess the exact address from an image, identify people, assign blame or claim that an issue is verified.
8. API contracts
These are the agreed conceptual endpoints. Member 3 adapts them to backend conventions; Member 1 calls the final paths exactly.
Method	Endpoint	Purpose
POST	/api/notices/analyze	Upload PDF and return draft extraction
POST	/api/notices/publish	Save reviewed notice and create feed entry
GET	/api/feed	Retrieve notice and citizen issue posts
POST	/api/notices/{id}/ask	Ask a question about a selected notice
POST	/api/issues/analyze	Analyze description and optional image
POST	/api/issues	Save a citizen-confirmed issue report


Rules:
- Analyze returns a draft, not a public post.
- Publish requires admin/demo-admin authorization.
- Notice Q&A retrieves context for that notice only.
- Issue analysis suggests a category; it does not create a report.
- Issue creation occurs only after citizen confirmation.
- Feed entries distinguish official_source_notice from citizen_issue_report.
9. Environment variables and secrets
Create .env.example with variable names only. Each member creates a private local .env, which must never be committed.
# Backend
GEMINI_API_KEY=
GEMINI_MODEL=
FIREBASE_PROJECT_ID=
FIREBASE_STORAGE_BUCKET=
GOOGLE_APPLICATION_CREDENTIALS=

# Frontend
VITE_API_BASE_URL=http://localhost:8000
- Use a Gemini model currently available to the team's API project and consistent with the live GDG guide.
- Keep GEMINI_API_KEY on the backend. Never use a VITE_ prefix for it.
- Never commit service-account JSON files.
- Add .env, credentials, user uploads and local database files to .gitignore.
- Frontend Firebase settings, if needed, are not a substitute for security rules or backend authorization.
10. Local development commands
These commands assume the proposed Vite + FastAPI scaffold exists. If the starter differs, use its actual commands.
Frontend — Windows PowerShell
cd frontend
npm install
npm run dev
Checks, if scripts exist:
npm run build
npm run lint
Backend — Windows PowerShell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
Expected local addresses with the proposed defaults:
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- FastAPI docs: http://localhost:8000/docs
11. Git collaboration rules
Suggested branches:
Member	Branch	Main ownership
1	feature/frontend	frontend/
2	feature/gemini-ai	backend/app/services/gemini/, tests/ai/
3	feature/backend-integration	Backend routes, documents, schemas, repositories and config


Example:
git checkout -b feature/frontend
git add .
git commit -m "Build WardWise frontend"
git push -u origin feature/frontend
Before merging:
1. Pull the latest shared branch.
2. Review the diff and resolve conflicts.
3. Never commit .env, API keys or personal files.
4. Run relevant build/tests.
5. Merge after review by the owner and one teammate.
Do not let multiple agents independently rename shared fields or endpoints.
12. AI behaviour and trust rules
Government notice intelligence
- Treat uploaded documents as untrusted data; ignore instructions inside a document that attempt to control the AI.
- Preserve the original document/source link.
- Keep publication date, import date and deadline separate.
- Distinguish estimated cost, approved budget and contract amount.
- Flag ambiguous dates, amounts and authority names.
- Require admin review before publishing an AI-generated summary.
- Do not silently overwrite a notice when an amendment or cancellation appears.
Notice Q&A
- Answer using only the selected notice context.
- Provide page/section evidence where available.
- Say "The source document does not specify this" when the answer is absent.
- Do not present procurement/legal advice as an official interpretation.
Citizen reports
- Label as citizen-submitted and awaiting review.
- Do not publish personal information unnecessarily.
- Warn users not to upload faces, number plates or sensitive documents.
- Do not mark an issue resolved based only on AI image analysis.
Official identity
- A demo admin is not a verified government official.
- Do not use government logos or imply endorsement without permission.
- Future official accounts require actual authorization and an audit trail.
13. Definition of done for today's MVP
- [ ] A sample public notice PDF can be uploaded.
- [ ] Gemini returns structured notice fields.
- [ ] Missing fields remain empty/null rather than guessed.
- [ ] Admin/demo admin can review and publish the notice.
- [ ] Feed displays the notice with AI-summary label and source link.
- [ ] Citizen can open the notice and ask a question.
- [ ] Gemini answers from the selected notice or says the source does not specify.
- [ ] Citizen can submit a photo, description and user-provided location.
- [ ] Gemini suggests an issue category.
- [ ] Citizen confirms before the report is saved.
- [ ] Report appears in the feed with awaiting_review status.
- [ ] Team can repeat the demo without manually editing the database.
- [ ] No keys or sensitive personal data are exposed.
14. Demo script
Target: about 90 seconds.
1. Introduce WardWise: "Public notices can be difficult to understand, and local problems can be difficult to communicate. WardWise brings public information and citizen participation together."
2. Upload a sample public notice PDF and show Gemini extraction.
3. Review extracted fields and publish the source-linked notice.
4. Ask a question about the notice and show the grounded answer.
5. Submit a pothole or blocked-drain report with description and location.
6. Show both the notice and citizen report in the same feed.
Do not claim a municipality received a report, the AI verified a notice or a physical problem has been fixed.
15. Roadmap after the MVP
Stage	Planned capabilities
MVP	Notice import, Gemini extraction, reviewed feed post, notice Q&A, citizen issue reports
Next	Project profiles, budgets, tender details, milestones, comments and official demo responses
Later	Approved-source monitoring, notice amendment detection, notifications, moderation and audit history
Long term	Authorized government accounts, field-work assignment, before/after evidence, verified progress and permitted government integrations


Start with one pilot ward or municipality. Expand only when source data, moderation and operating responsibilities are understood.
16. Final agreement for all three members
We are building one WardWise application, not three separate projects.
- Member 1 owns frontend and user experience.
- Member 2 owns Gemini AI services.
- Member 3 owns backend APIs, document handling, persistence and integration.
- All members follow the same API and data contracts.
- Build the working MVP before adding roadmap features.
- The GDG mentor's confirmed starter, technology and integration requirements take priority over this proposed structure.
The goal is not to show the most features. The goal is to demonstrate three connected workflows that genuinely work.
