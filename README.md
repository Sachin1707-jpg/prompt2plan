# Prompt2Plan

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Frontend](https://img.shields.io/badge/Frontend-React%2019%20%7C%20Vite%208%20%7C%20TypeScript-2563EB.svg)](#tech-stack)
[![Backend](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Pydantic%20v2-0F172A.svg)](#tech-stack)
[![Database](https://img.shields.io/badge/Database-Supabase%20PostgreSQL-059669.svg)](#database-schema--migrations)

**Prompt2Plan** converts unstructured client project requests (emails, Slack threads, call notes, raw scope drafts) into **evidence-verified requirement analyses, editable project briefs, client clarification emails, interactive persistent checklists, and compact multi-page PDF project reports**.

Every confirmed requirement is verified verbatim against the original client text so AI assumptions are never presented as confirmed client facts.

---

## Table of Contents

- [Key Features](#key-features)
- [Architecture Overview](#architecture-overview)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Database Schema & Migrations](#database-schema--migrations)
- [API Reference](#api-reference)
- [Deterministic Completeness Scoring](#deterministic-completeness-scoring)
- [Getting Started (Local Development)](#getting-started-local-development)
- [Environment Variables](#environment-variables)
- [Google Cloud & Firebase Setup](#google-cloud--firebase-setup)
- [Testing & Verification](#testing--verification)
- [Deployment Guide](#deployment-guide)
- [Security Considerations](#security-considerations)
- [Known Limitations](#known-limitations)
- [License](#license)

---

## Key Features

- **Structured AI Requirement Analysis:** Extracts project summaries, deliverables, constraints, responsibilities, vague terms, scope risks, prioritized client questions, and checklists using **Google Gemini (`google-genai` Interactions API)** with strict JSON schema output.
- **Independent Evidence Verification Engine:**
  - Three-state classification: `confirmed`, `unclear`, and `missing`.
  - Verbatim quote verification with whitespace normalization (original casing preserved).
  - Unverified quotes are rejected/downgraded — never replaced with fabricated evidence.
  - Duplicate ID normalization, category validation, and semantic risk deduplication.
- **Deterministic Completeness & Risk Scoring:** Weighted, reproducible scoring across 7 project categories (conditional categories excluded when non-applicable) instead of arbitrary LLM scores.
- **Editable 10-Section Project Brief:** Cleanly separated from original AI findings; unresolved details remain explicitly labelled `To be confirmed`, with one-click copy for the complete brief, individual questions, and checklist.
- **Authentication & Persistent Workspaces:**
  - **Landing Page → Login / Sign Up → Protected Dashboard** flow powered by **Firebase Authentication** (Google OAuth + Email/Password, password visibility toggle, password reset, session persistence).
  - Backend verifies Firebase ID tokens on every protected route and enforces strict per-user ownership isolation across conversations, drafts, Gmail tokens, reports, checklists, clarifications, and decisions.
- **AI Clarification Email Generator & Per-User Gmail Sending:**
  - Generates concise clarification emails directly from verified project analysis without re-asking answered items or leaking internal risk scores.
  - Sends emails from **each user's own Gmail account** via **Google OAuth 2.0 Authorization Code Flow + Gmail API** (`https://www.googleapis.com/auth/gmail.send`).
  - Refresh tokens are encrypted at rest with **Fernet** (`TOKEN_ENCRYPTION_KEY`) and never exposed to the frontend or logs.
  - Explicit user review and confirmation required before every send; duplicate sends blocked (`409`); drafts preserved on failure; `mailto:` fallback available when OAuth is not connected.
- **Versioned Final Project Report & Compact PDF Export:**
  - Combines conversation history, verified analysis, clarification answers, decisions (with edit history), roadmap, persistent checklist (`pending`, `in_progress`, `completed`, `blocked`), risks, and final brief.
  - Preserves previous report snapshots (`Version 1`, `Version 2`, ...) and deduplicates checklist items across regenerations so manual status updates persist in PostgreSQL.
  - Generates SaaS-styled **multi-page ReportLab PDFs** covering all 13 sections in a compact layout (**3 pages** for standard projects, **≤6 pages** for large multi-module projects) with XML escaping, `repeatRows=1` tables, and two-pass `Page X of Y` numbering.
- **Audio Recording Upload & Gemini Transcription:**
  - Two input modes inside the workspace: **Paste Text** (unchanged) and **Upload Audio Recording** (drag-and-drop, file browse, audio playback preview, optional language hint for Auto / English / Hindi / Hinglish / Other, consent notice).
  - Supports `MP3`, `WAV`, `M4A`, `MP4`, `WEBM`, `OGG`, and `FLAC` up to **25 MB** (configurable via `AUDIO_MAX_FILE_SIZE_MB`) with extension, MIME, and magic-byte validation.
  - Uses the existing `GeminiClient` (`gemini-3.5-flash-lite` via Interactions API): inline base64 up to 14 MB, Gemini Files API above 14 MB with guaranteed cleanup of both local temp files and remote uploaded files.
  - Step-by-step approval workflow: **Transcribe → Review/Edit Transcript → Generate Clean Project Request → Edit/Approve → Existing Analysis Engine** (storing text/audio provenance in PostgreSQL without storing raw audio bytes).

---

## Architecture Overview

```mermaid
flowchart LR
    U[User Browser] --> FE[React + Vite + TS<br/>Vercel]
    FE -->|Firebase Auth SDK| FB[Firebase Auth<br/>Google & Email/Pass]
    FE -->|Bearer Firebase ID Token| BE[FastAPI Backend<br/>Render]
    BE -->|Verify ID Token| FB
    BE -->|Structured JSON| AI[Google Gemini API<br/>google-genai]
    BE --> VER[Verification Engine<br/>Evidence + Scoring + Risks]
    VER --> BE
    BE -->|SQLAlchemy 2 + psycopg3| DB[(Supabase PostgreSQL)]
    BE -->|OAuth 2.0 + Encrypted Tokens| GM[Gmail API]
    BE -->|ReportLab| PDF[Compact 5-6 Page PDF]
```

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), React Router v7, Lucide React, Firebase JS SDK v13 |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, Uvicorn, `httpx`, Cryptography (Fernet), ReportLab 5 |
| **AI & Verification** | Google Gemini API via official `google-genai` SDK + custom deterministic verification engine |
| **Database & ORM** | Supabase PostgreSQL, SQLAlchemy 2.x, `psycopg[binary]` (psycopg3), Alembic |
| **Auth & Email** | Firebase Authentication, Google OAuth 2.0 Authorization Code Flow, Gmail API REST |
| **Testing** | `pytest` + `pypdf` (backend & PDF verification), Vitest + React Testing Library + jsdom (frontend) |
| **Deployment** | Vercel (frontend), Render (backend) |

---

## Project Structure

```text
prompt2plan/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── analysis/       # AnalysisDashboard, RequirementsPanel, EvidenceQuotesList, VagueTermsList, ScopeRisksList
│   │   │   ├── auth/           # GoogleAuthButton, LoginForm, SignupForm, ProtectedRoute, PublicOnlyRoute
│   │   │   ├── brief/          # ProjectBriefEditor, ClientQuestions, EditableListSection
│   │   │   ├── checklist/      # ChecklistPanel
│   │   │   ├── common/         # Badge, Button, Card, EmptyState, ErrorBanner, LoadingState, Logo, SectionHeader
│   │   │   ├── dashboard/      # RequestInputPanel, SummaryStatCard
│   │   │   ├── email/          # EmailComposerModal (Gmail OAuth connect/disconnect, preview, edit, confirm send)
│   │   │   ├── layout/         # DashboardLayout, Header, Sidebar
│   │   │   └── report/         # FinalReportPanel (versioned reports, persistent checklist, clarifications, PDF export)
│   │   ├── contexts/           # AuthContext
│   │   ├── hooks/              # useAnalysis, useChecklist, useClipboard
│   │   ├── pages/              # LandingPage, AuthPage, UserDashboard, WorkspacePage
│   │   ├── services/           # analysisApi, conversationApi, emailApi, reportApi, firebase
│   │   ├── test/               # app.test.tsx (Vitest end-to-end UI suite)
│   │   ├── types/              # auth.ts, brief.ts
│   │   └── utils/              # authErrors.ts, cn.ts, formatBrief.ts
│   ├── .env.example
│   ├── package.json
│   └── vite.config.ts
├── backend/
│   ├── app/
│   │   ├── ai/                 # gemini_client.py, prompts.py, analyzer.py, output_parser.py
│   │   ├── api/routes/         # health.py, analysis.py, conversations.py, email.py, reports.py
│   │   ├── core/               # encryption.py, exceptions.py, firebase_auth.py, security.py
│   │   ├── database/           # connection.py, models.py, session.py
│   │   ├── models/             # request.py, response.py
│   │   ├── schemas/            # analysis.py, conversation.py, email.py, report.py
│   │   ├── services/           # analysis, brief, conversation, email, gmail_oauth, pdf, report, user
│   │   ├── utils/              # text_utils.py
│   │   ├── verification/       # evidence_validator, requirement_validator, completeness, risk_analyzer
│   │   ├── config.py
│   │   └── main.py
│   ├── alembic/
│   │   ├── versions/
│   │   │   ├── 0001_initial_schema.py
│   │   │   ├── 0002_email_drafts.py
│   │   │   ├── 0003_gmail_oauth.py
│   │   │   └── 0004_project_reports.py
│   │   └── env.py
│   ├── tests/                  # 10 pytest test modules (59 tests)
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── docs/
├── .gitignore
├── LICENSE
└── README.md
```

---

## Database Schema & Migrations

All migrations are additive and managed via **Alembic**:

| Revision | Tables Created | Purpose |
| --- | --- | --- |
| `0001_initial_schema` | `users`, `conversations`, `messages` | Firebase-synced users and project analysis conversation history (`metadata` JSONB) |
| `0002_email_drafts` | `email_drafts` | Clarification email drafts, edits, and delivery status (`draft`, `sent`, `failed`) |
| `0003_gmail_oauth` | `gmail_connections`, `oauth_states` | Per-user Fernet-encrypted Gmail refresh tokens and short-lived single-use CSRF states |
| `0004_project_reports` | `project_reports`, `project_checklist_items`, `project_decisions`, `clarification_answers` | Versioned report snapshots, persistent deduplicated checklists, decision history, and saved client answers |
| `0005_audio_input_source` | `messages.input_source` (column + check constraint) | Tracks whether a message originated from `text` or `audio` (provenance stored in `messages.metadata` JSONB; no raw audio bytes in PostgreSQL) |

Apply migrations:

```bash
cd backend
alembic upgrade head
```

---

## API Reference

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` when the backend is running.

### Health & User
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Service health check |
| `GET` | `/health/db` | Public | Executes `SELECT 1` safely without leaking connection details |
| `GET` | `/api/me` | Firebase | Returns the authenticated user's profile synced in PostgreSQL |

### Analysis & Brief
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/analyze` | Firebase | Validates input, runs Gemini analysis + verification + scoring, saves turn (and optional `audio_metadata`) to PostgreSQL |
| `POST` | `/api/brief/generate` | Public | Generates a 10-section editable project brief from a verified analysis response |

### Audio Recording & Transcription
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/audio/transcribe` | Firebase | Multipart upload (`MP3`/`WAV`/`M4A`/`MP4`/`WEBM`/`OGG`/`FLAC`, max 25 MB), Gemini transcription preserving original language, temp file cleanup |
| `POST` | `/api/audio/clean-request` | Firebase | Rewrites an approved/edited transcript into a clean, faithful project request without inventing details |

### Conversations
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/conversations` | Firebase | Lists the authenticated user's saved conversations |
| `POST` | `/api/conversations` | Firebase | Creates a new conversation |
| `PATCH` | `/api/conversations/{conversation_id}` | Firebase | Renames an owned conversation |
| `DELETE` | `/api/conversations/{conversation_id}` | Firebase | Deletes an owned conversation (cascades children) |
| `GET` | `/api/conversations/{conversation_id}/messages` | Firebase | Retrieves full message history |
| `POST` | `/api/conversations/{conversation_id}/messages` | Firebase | Appends a message to an owned conversation |

### Clarification Emails & Gmail OAuth 2.0
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/email/status` | Firebase | Reports active provider (`gmail_api` or `mailto_fallback`) |
| `GET` | `/api/email/oauth/connect` | Firebase | Generates Google OAuth 2.0 consent URL with single-use CSRF `state` |
| `GET` | `/api/email/oauth/callback` | State CSRF | Exchanges auth code, encrypts refresh token, redirects back to frontend |
| `GET` | `/api/email/oauth/status` | Firebase | Returns connection flag and authorized email (never exposes tokens) |
| `DELETE` | `/api/email/oauth/disconnect` | Firebase | Best-effort revokes Google token and deletes stored credentials |
| `GET` | `/api/email/drafts/{conversation_id}` | Firebase | Lists saved email drafts for an owned conversation |
| `POST` | `/api/email/generate` | Firebase | Generates or regenerates a draft from verified analysis |
| `PATCH` | `/api/email/drafts/{draft_id}` | Firebase | Saves subject/body/recipient edits |
| `POST` | `/api/email/send` | Firebase | Sends an explicitly approved draft (`confirm_send: true`) via user's Gmail API |

### Final Project Reports & PDF Export
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/reports/conversations/{conversation_id}/generate` | Firebase | Creates and persists a new versioned report snapshot (`v1`, `v2`, ...) |
| `GET` | `/api/reports/conversations/{conversation_id}/latest` | Firebase | Fetches latest report hydrated with live checklist, decision, and answer states |
| `GET` | `/api/reports/conversations/{conversation_id}/versions` | Firebase | Lists all saved versions for a conversation |
| `GET` | `/api/reports/{report_id}` | Firebase | Fetches a specific owned report version |
| `GET` | `/api/reports/{report_id}/pdf` | Firebase | Streams the compact multi-page ReportLab PDF (`application/pdf`) |
| `POST` | `/api/reports/conversations/{conversation_id}/checklist` | Firebase | Adds a manual task (deduplicated by `source_key`) |
| `PATCH` | `/api/reports/checklist/{item_id}` | Firebase | Updates task status (`pending`, `in_progress`, `completed`, `blocked`) or metadata |
| `PATCH` | `/api/reports/clarifications/{clarification_id}` | Firebase | Saves/edits a client answer and syncs confirmed decisions |
| `PATCH` | `/api/reports/decisions/{decision_id}` | Firebase | Updates decision status/statement and appends to audit `history` |

---

## Deterministic Completeness Scoring

Defined in `backend/app/verification/completeness.py`:

| Category | Base Weight | Applicability |
| --- | :---: | --- |
| `scope` | 20 | Always applicable |
| `features` | 20 | Always applicable |
| `deliverables` | 15 | Always applicable |
| `timeline` | 15 | Always applicable |
| `responsibilities` | 10 | Conditional (only when mentioned/flagged) |
| `constraints` | 10 | Conditional (only when mentioned/flagged) |
| `acceptance_criteria` | 10 | Conditional (only when mentioned/flagged) |

```text
score = round(100 * sum(weight_c * score_c for c in applicable) / sum(weight_c for c in applicable))
```

- **High:** `score >= 75`
- **Medium:** `45 <= score < 75`
- **Low:** `score < 45`

---

## Getting Started (Local Development)

### Prerequisites

- **Node.js** 18+ and `npm`
- **Python** 3.12 (recommended via `uv` or standard `venv`)
- A **Supabase PostgreSQL** database URL
- A **Firebase** project with Email/Password and Google providers enabled
- A **Google Gemini API key** and model name (e.g., `gemini-3.5-flash-lite`)
- *(Optional for live Gmail sending)* A **Google Cloud OAuth 2.0 Web Client** with Gmail API enabled

### 1. Clone the Repository

```bash
git clone https://github.com/Sachin1707-jpg/prompt2plan.git
cd prompt2plan
```

### 2. Backend Setup

```bash
cd backend
cp .env.example .env

# Create & activate virtual environment
uv venv --python 3.12 .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

uv pip install -r requirements.txt

# Apply database migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- API base URL: `http://127.0.0.1:8000`
- OpenAPI docs: `http://127.0.0.1:8000/docs`
- DB health check: `GET http://127.0.0.1:8000/health/db`

> **Tip (Windows):** After making backend code changes when running without `--reload`, stop the previous `uvicorn` process before restarting so new routes are loaded cleanly.

### 3. Frontend Setup

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`

---

## Environment Variables

> **Never commit `.env` files or expose backend secrets (`GEMINI_API_KEY`, `DATABASE_URL`, `GOOGLE_CLIENT_SECRET`, `TOKEN_ENCRYPTION_KEY`) to the frontend or any `VITE_` variable.**

### Backend (`backend/.env`)

| Variable | Required | Description |
| --- | :---: | --- |
| `APP_NAME` | No | Service name (default: `Prompt2Plan API`) |
| `APP_ENV` | No | `development` / `production` |
| `APP_VERSION` | No | API version string (default: `0.1.0`) |
| `API_PREFIX` | No | Route prefix (default: `/api`) |
| `CORS_ORIGINS` | Yes | Comma-separated allowed frontend origins |
| `MAX_REQUEST_LENGTH` | No | Max input characters for analysis (default: `10000`) |
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `GEMINI_MODEL` | Yes | Gemini model identifier (never hardcoded in source) |
| `GEMINI_TIMEOUT_SECONDS` | No | Upstream AI request timeout (default: `45`) |
| `AUDIO_MAX_FILE_SIZE_MB` | No | Maximum uploaded audio recording size in MB (default: `25`) |
| `DATABASE_URL` | Yes | Supabase PostgreSQL connection URI (special characters URL-encoded safely by `connection.py`) |
| `FIREBASE_PROJECT_ID` | Yes | Firebase project ID for verifying ID tokens |
| `GOOGLE_APPLICATION_CREDENTIALS` | No | Optional path to Firebase Admin service account JSON |
| `GOOGLE_CLIENT_ID` | For Gmail | Google OAuth 2.0 Web Client ID |
| `GOOGLE_CLIENT_SECRET` | For Gmail | Google OAuth 2.0 Web Client Secret |
| `GOOGLE_REDIRECT_URI` | For Gmail | Must match Google Cloud Console (e.g. `http://localhost:8000/api/email/oauth/callback`) |
| `FRONTEND_URL` | For Gmail | Redirect destination after OAuth callback (e.g. `http://localhost:5173`) |
| `TOKEN_ENCRYPTION_KEY` | For Gmail | Fernet key generated via `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `OAUTH_STATE_TTL_SECONDS` | No | OAuth CSRF state expiry in seconds (default: `600`) |

### Frontend (`frontend/.env`)

| Variable | Required | Description |
| --- | :---: | --- |
| `VITE_API_BASE_URL` | Yes | FastAPI backend URL (e.g. `http://localhost:8000`) |
| `VITE_FIREBASE_API_KEY` | Yes | Firebase Web App API key |
| `VITE_FIREBASE_AUTH_DOMAIN` | Yes | Firebase Auth domain |
| `VITE_FIREBASE_PROJECT_ID` | Yes | Firebase project ID |
| `VITE_FIREBASE_APP_ID` | Yes | Firebase Web App ID |
| `VITE_FIREBASE_STORAGE_BUCKET` | No | Optional Firebase config field |
| `VITE_FIREBASE_MESSAGING_SENDER_ID` | No | Optional Firebase config field |
| `VITE_FIREBASE_MEASUREMENT_ID` | No | Optional Firebase Analytics ID |

---

## Google Cloud & Firebase Setup

1. **Firebase Console**
   - Enable **Authentication → Sign-in method → Email/Password** and **Google**.
   - Add your local (`localhost`) and production Vercel domains under **Authorized domains**.
   - Copy the Web App config into `frontend/.env` and set `FIREBASE_PROJECT_ID` in `backend/.env`.
2. **Google Cloud Console (for per-user Gmail API sending)**
   - Enable **Gmail API** under *APIs & Services → Library*.
   - Create an **OAuth 2.0 Client ID (Web application)**:
     - Authorized JavaScript origins: `http://localhost:5173` (and your Vercel URL)
     - Authorized redirect URIs: `http://localhost:8000/api/email/oauth/callback` (and your Render callback URL)
   - While in **Testing** mode, add authorized Gmail addresses under *OAuth consent screen → Test users*.
   - Before public launch, complete Google OAuth verification for the sensitive `https://www.googleapis.com/auth/gmail.send` scope.

---

## Testing & Verification

### Backend Tests (`pytest`)

```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v        # Windows PowerShell
# ./venv/bin/python -m pytest -v               # macOS / Linux
```

Latest verified run: **`59 passed`** covering health, DB connectivity, Firebase auth rejection, AI error mapping, evidence verification, deterministic completeness scoring, risk deduplication, brief generation, email drafting, Gmail OAuth CSRF/encryption/isolation, report lifecycle, checklist persistence, clarification syncing, and multi-page ReportLab PDF rendering (`<=6` pages verified via `pypdf`).

### Frontend Tests & Production Build

```bash
cd frontend
npm test        # Vitest + React Testing Library (latest verified: 11 passed)
npm run build   # TypeScript check + Vite production bundle
```

---

## Deployment Guide

### Frontend → Vercel
- Root Directory: `frontend`
- Build Command: `npm run build`
- Output Directory: `dist`
- Configure all `VITE_*` variables with production values (`VITE_API_BASE_URL` pointing to your Render backend URL).

### Backend → Render
- Root Directory: `backend`
- Build Command: `pip install -r requirements.txt`
- Start Command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Configure all required backend environment variables (`CORS_ORIGINS` and `FRONTEND_URL` set to your Vercel origin, `GOOGLE_REDIRECT_URI` set to your Render callback URL).

---

## Security Considerations

- **No secrets in frontend or Git:** `.gitignore` excludes all `.env` files (keeping only `.env.example`).
- **Token encryption at rest:** Gmail refresh tokens are encrypted using Fernet (`TOKEN_ENCRYPTION_KEY`) and never returned in API responses or logs.
- **CSRF protection:** OAuth `state` values are cryptographically random, SHA-256 hashed in PostgreSQL, short-lived, single-use, and bound to the authenticated Firebase user.
- **Ownership isolation:** Every database query derives identity strictly from the verified Firebase ID token — never from a frontend-supplied `user_id`.
- **Safe PDF rendering:** All dynamic text is XML-escaped before ReportLab `Paragraph` rendering.
- **Key rotation:** Always rotate any API key, database password, or OAuth client secret immediately if ever exposed outside `.env`.

---

## Known Limitations

- **Real Gmail sending** requires manual browser consent with a configured Google Cloud **Test user** (automated tests mock OAuth/Gmail API calls and never send real emails).
- **Google OAuth production publishing:** Public non-test Gmail users require Google OAuth app verification for the `gmail.send` scope.
- **AI provider note:** Although the project originally planned Groq integration, the implemented AI engine uses **Google Gemini (`google-genai`)**.
- **Final Report synthesis:** Report generation is intentionally deterministic from saved conversation messages, verified analyses, decisions, and clarifications to prevent fabricated details and keep regeneration fast and reproducible.

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
