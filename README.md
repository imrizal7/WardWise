# WardWise

**AI-powered civic information and community engagement platform.**

WardWise helps citizens understand public notices and stay informed about their local communities. It uses AI to extract and analyze public notice information, including Nepali-language tender documents, and presents the key information in English through a community feed.

## Features

- **Smart Notice Extraction:** Import public notices from PDF and image files.
- **AI-Powered Analysis:** Extract important information from Nepali and English notices and generate English summaries.
- **Community Feed:** Publish analyzed notices in a centralized feed for citizens.
- **Notice Q&A:** Ask questions about published notices and get context-based answers.
- **Issue Reporting:** Submit community issues and receive AI-assisted classification.
- **Local Data Storage:** Store notices, reports, questions, and feed records using SQLite.

## How It Works

1. Import a public notice or tender document.
2. AI extracts and analyzes its contents.
3. Key information is presented in an accessible English format.
4. Publish the analyzed notice to the community feed.
5. Citizens can explore notices, ask questions, and report local issues.

## Tech Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI | Google Gemini API |
| Database | SQLite |
| Document Processing | PyPDF, Gemini |

## Getting Started

### Prerequisites

- Python
- Node.js and npm
- Google Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/sakshyam-hola/WardWise-.git
cd WardWise
```

### 2. Configure the backend

Create and activate a virtual environment:

```bash
python -m venv .venv
```

**Windows (PowerShell):**
```powershell
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
source .venv/bin/activate
```

Install backend dependencies:

```bash
pip install -r backend/requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` in the project root.

**Windows:**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Add your Gemini API key to `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Keep the `.env` file private. Never commit it to GitHub.

### 4. Start the backend

From the project root:

```bash
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Backend health check:

```text
http://localhost:8000/health
```

### 5. Start the frontend

Open a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite in your terminal.

## Testing

**Backend:**
```bash
python -m pytest -q
```

**Frontend lint:**
```bash
cd frontend
npm run lint
```

**Frontend production build:**
```bash
npm run build
```

## Project Status

WardWise is currently being developed as a prototype for the **GDG Buildathon**. Later on, we will add more features in this project to represent in local level to higher level authorities.

The current focus is on making public information easier to understand and improving access to community-level information. Additional features, functionality, and frontend improvements are planned for future development.

## Security & Privacy

- Gemini API credentials are stored in backend environment variables.
- Secret files must never be committed to the public repository.
- AI-generated information should be reviewed against the original public notice before being treated as authoritative.


## Team

| Name | GitHub |
|---|---|
| Sudarshan Rijal | [@imrizal7](https://github.com/imrizal7) |
| Sushant Roy Yadav | [@sushantroy404](https://github.com/sushantroy404) |
| Sakshyam Timsina | [@sakshyam-hola](https://github.com/sakshyam-hola) |

---

**WardWise — Making public information easier to understand and access.**
