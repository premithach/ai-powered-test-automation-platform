# Backend — AI-Powered Test Automation Platform

## AI providers

Install requirements.txt and run `python -m alembic upgrade head` from backend before starting the API. Open **AI settings** under Tools after signing in. The active provider applies to the entire account. Each provider retains its own model and key. **Test connection** sends a short prompt without saving. **Save and activate** selects that provider even if no key is supplied. Leave the key empty to keep a saved key. Check **Remove saved key** and save to delete it.

| Provider | Default model | Setup |
| --- | --- | --- |
| Gemini | gemini-3.1-flash-lite | [Create a key](https://aistudio.google.com/api-keys) using a free-tier project. Quotas and billing depend on Google. |
| OpenAI | gpt-4o-mini | Use an API key for a Responses model with structured outputs. |
| DeepSeek | deepseek-flash | Use a DeepSeek API key and a chat model with JSON mode. |
| Ollama | qwen2.5-coder:7b | Install Ollama on the API machine. Run `ollama pull qwen2.5-coder:7b` or enter another installed local model ID. The local service must listen on 127.0.0.1:11434. |

Testflow never switches automatically to another provider. Cloud generation sends the applicable requirement or approved test case and may include indexed source excerpts. Check provider terms before using private data. A successful connection test checks basic inference only. Generation also requires valid structured output.

UI keys are encrypted with Fernet. Back up backend/data/.ai-key separately from the database or supply a stable AI_SETTINGS_KEY (a Fernet key). Keep the key file private. A local worker running as the same OS user could read both files, so run only trusted scripts. Use loopback or HTTPS. For optional server-managed credentials set AI_ENV_USER_ID to the intended account ID and set GEMINI_API_KEY, OPENAI_API_KEY or DEEPSEEK_API_KEY. A saved key overrides that account's environment key. Removing a saved key restores the server key if present. Existing OpenAI installations should set AI_ENV_USER_ID and select OpenAI in settings.

Authenticated /api/v1/ai-settings supports GET for redacted profiles, PUT to save and activate, and POST for a connection test. The request fields are provider, model, optional api_key and remove_key. Every provider still passes through the same draft and approval workflow.

## Implemented local API

The backend uses FastAPI and SQLAlchemy, with PostgreSQL selected through `DATABASE_URL` and SQLite retained for local development and tests. Schema changes are managed with Alembic; the application does not create or alter database tables at startup. Copy `.env.example` to `.env`, install `requirements.txt`, apply migrations, then start from this directory with `uvicorn app.main:app --reload --port 8000`. Interactive docs are at `/docs`.

Accounts use PBKDF2 password hashes and 30-day opaque bearer sessions. API project and resource reads are scoped to the signed-in account. The `/api/v1` API includes sign up, sign in, sign out, projects, requirements, document upload and extraction (`txt`, `md`, `csv`, `docx`, and `pdf`), AI test-case generation and review, Playwright draft generation and editing, reports, execution history, repository indexing/search, and assistant guidance. Configure Gemini, OpenAI, DeepSeek or Ollama in AI settings. Without a cloud key, chat gives local guidance and generation asks for configuration. Public GitHub repositories can be indexed without credentials; set `GITHUB_TOKEN` on the backend for private repos and higher API limits.

Generated test cases remain drafts until approved. Approved cases can be sent to the selected AI provider to produce a Playwright TypeScript draft, with bounded indexed repository context from that case's project when available. Script output is structurally validated and stored as a draft. Users must approve both the test case and script; editing a script returns it to Draft. Local execution requires explicit configuration. See the local worker setup below. Streaming AI, email verification, password reset, and failure analysis remain future integrations. Configure PyMuPDF for PDF extraction. Treat this implementation as a local development application, not a hardened public deployment.

Test-case generation sends the authenticated requirement's description (including text extracted from uploaded documents), acceptance criteria, and source filename to the selected provider through the backend. The API requests structured JSON output and then validates it against a strict Pydantic model, including the four required scenario categories, before saving any cases as drafts. Provider errors, timeouts, incomplete output, and invalid responses return explicit errors and save no cases. Only the backend calls the configured provider.

Python-based backend responsible for business logic, AI workflows, data management, repository integration and automated test execution.

## Overview

The backend powers the AI-Powered Test Automation Platform.

It provides REST APIs for application operations and AG-UI-compatible communication for interactive AI workflows.

The backend is responsible for:

- User authentication and authorization.
- Project and requirement management.
- AI-powered requirement analysis.
- Test case generation and validation.
- GitHub repository integration.
- Source-code indexing and retrieval.
- Playwright script generation.
- Automated test execution orchestration.
- AI-powered execution failure analysis.
- Reports and analytics.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python |
| API Framework | FastAPI |
| Data Validation | Pydantic |
| ORM | SQLAlchemy |
| Database | PostgreSQL |
| Database Migrations | Alembic |
| Vector Search | pgvector |
| AI Integration | Gemini, OpenAI, DeepSeek or Ollama |
| Background Jobs | Celery |
| Task Queue | Redis |
| Browser Automation | Playwright |
| Document Processing | PyMuPDF, python-docx |
| Testing | Pytest |

## Backend Architecture

The backend follows a modular, layered architecture.

```text
backend/
├── app/
│   ├── api/
│   │   ├── routes/
│   │   └── agent/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   ├── ai/
│   │   ├── analyzers/
│   │   ├── generators/
│   │   ├── prompts/
│   │   ├── retrieval/
│   │   └── tools/
│   ├── integrations/
│   ├── workers/
│   ├── repositories/
│   └── main.py
├── alembic/
├── tests/
├── requirements.txt
├── .env.example
└── README.md
```

### Layer Responsibilities

- **API:** HTTP endpoints and AG-UI event streaming.
- **Core:** Configuration, security and shared application settings.
- **Services:** Business logic and workflow coordination.
- **AI:** Requirement analysis, test generation, RAG and failure investigation.
- **Models:** Database entities.
- **Schemas:** Request and response validation.
- **Repositories:** Database access and queries.
- **Integrations:** Gemini, OpenAI, DeepSeek, Ollama, GitHub and external services.
- **Workers:** Long-running background jobs.

## Core Modules

### 1. Authentication and Authorization

- User registration and login.
- Authentication token management.
- Current-user information.
- Project-level access validation.
- User data isolation.

### 2. Project Management

- Create, view, update and archive projects.
- Associate requirements and repositories with projects.
- Maintain project ownership.

### 3. Requirement Management

- Create and update requirements.
- Upload and process requirement documents.
- Extract acceptance criteria.
- Store requirement content.
- Identify missing or unclear information.

### 4. AI Requirement Analyzer

Analyze requirements to identify:

- Functional requirements.
- Acceptance criteria.
- Business rules.
- Preconditions.
- Expected outcomes.
- Missing information and ambiguities.

Return structured output that can be reviewed and stored.

### 5. AI Test Case Generator

Generate structured test cases covering positive, negative, boundary and edge scenarios.

Validate:

- Response schema.
- Requirement traceability.
- Duplicate scenarios.
- Missing test steps.
- Expected results.

Generated test cases remain drafts until approved.

### 6. GitHub Integration and RAG

- Connect repositories.
- Retrieve relevant source files.
- Respect repository ignore rules.
- Split source code into meaningful chunks.
- Generate embeddings.
- Store embeddings using pgvector.
- Retrieve relevant code for AI workflows.
- Provide source references.

Repository content must be treated as untrusted input.

### 7. Playwright Script Generator

Generate automation scripts from approved test cases using available application context.

- Use existing application selectors and conventions where possible.
- Generate assertions and test steps.
- Validate generated scripts.
- Store scripts and versions.
- Require approval before execution.

### 8. Test Execution Engine

Coordinate execution using a local Playwright worker.

The FastAPI process must not execute arbitrary generated scripts directly.

Execution capabilities:

- Queue execution jobs.
- Start and monitor test runs.
- Capture screenshots and logs.
- Collect browser console and network errors.
- Store execution results.
- Support cancellation and timeouts.

### 9. AI Failure Investigator

Analyze test failures using execution evidence and relevant application context.

Return:

- Failure classification.
- Error summary.
- Supporting evidence.
- Probable root cause.
- Confidence level.
- Suggested investigation or fixes.

### 10. Reports and Analytics

Provide project-level testing metrics, execution history and requirement coverage.

## API Structure

All REST APIs will use the `/api/v1` prefix.

| Module | Example endpoint |
|---|---|
| Authentication | `/api/v1/auth/register` |
| Authentication | `/api/v1/auth/login` |
| Projects | `/api/v1/projects` |
| Requirements | `/api/v1/projects/{id}/requirements` |
| Test Cases | `/api/v1/requirements/{id}/test-cases` |
| GitHub | `/api/v1/github/repositories` |
| Repositories | `/api/v1/repositories/{id}/index` |
| Automation | `/api/v1/test-cases/{id}/generate-script` |
| Execution | `/api/v1/scripts/{id}/execute` |
| Reports | `/api/v1/projects/{id}/reports` |

AI workflows will use an AG-UI-compatible streaming endpoint.

## AI Workflow Architecture

The initial implementation will use controlled workflows instead of a complex multi-agent system.

```text
Requirement
     |
     v
Requirement Analyzer
     |
     v
Test Case Generator
     |
     v
Output Validator
     |
     v
QA Approval
     |
     v
Playwright Generator
     |
     v
Script Validator
     |
     v
QA Approval
     |
     v
Execution Engine
     |
     v
Failure Investigator
```

Human approval is required before consequential actions.

## Database and migrations

SQLAlchemy models in `app/models.py` describe the existing application tables. Alembic's baseline revision is `alembic/versions/20261202_0001_initial_schema.py`. `DATABASE_URL` takes precedence; with it blank, SQLite uses `DATABASE_PATH` (default `./data/workspace.db`). The app never creates or modifies schema on startup.

For PostgreSQL, create a database and configure a SQLAlchemy URL, for example:

```dotenv
DATABASE_URL=postgresql+psycopg://testflow:change-me@localhost:5432/testflow
```

Keep credentials out of source control. A fresh database is created with `alembic upgrade head`. For an existing Phase 1 database whose tables already match the current application schema, back it up and use `alembic stamp head` to establish the migration baseline without recreating or changing its data. Do not run `upgrade head` against an existing unversioned database; inspect and back it up first.

### Windows PowerShell PostgreSQL setup

```powershell
Set-Location C:\Users\premi\ai-powered-test-automation-platform\backend
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.13 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .\.env)) { Copy-Item .env.example .env }
# Edit .env and set DATABASE_URL to your PostgreSQL connection string.
& .\.venv\Scripts\python.exe -m alembic upgrade head
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Migration operations (run from `backend` with `.env` configured):

```powershell
& .\.venv\Scripts\python.exe -m alembic current
& .\.venv\Scripts\python.exe -m alembic history
& .\.venv\Scripts\python.exe -m alembic upgrade head
& .\.venv\Scripts\python.exe -m alembic downgrade -1
& .\.venv\Scripts\python.exe -m alembic downgrade base
```

Use `downgrade -1` for a one-revision rollback. `downgrade base` removes all tables managed by the initial migration and is destructive.

SQLite local setup needs no database server: leave `DATABASE_URL` blank and optionally set `DATABASE_PATH`.

Planned entities include:

- Users
- Projects
- Requirements
- Requirement Versions
- Test Scenarios
- Test Cases
- Test Case Steps
- Repositories
- Indexed Files
- Code Chunks
- Automation Scripts
- Test Executions
- Test Results
- Execution Artifacts
- AI Conversations
- AI Messages
- AI Runs

Local embeddings use MiniLM. PostgreSQL vector distance is optional when pgvector is installed. See the [requirements audit](../docs/requirements-audit.md).

## Local Development Setup

### Prerequisites

- Python 3.13
- Git

The API runs locally with SQLite by default. Use AI settings for cloud credentials or a local Ollama model. Set both `GITHUB_TOKEN` and `GITHUB_USER_ID` for private repository access or `GITHUB_CLIENT_ID` for public device authorization.

### Windows PowerShell setup

```powershell
Set-Location C:\Users\premi\ai-powered-test-automation-platform\backend

# Keep an existing environment. Create one only if this file is absent.
if (-not (Test-Path .\.venv\Scripts\python.exe)) { py -3.13 -m venv .venv }

# Use the environment's interpreter directly; activation is optional.
& .\.venv\Scripts\python.exe --version
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path .\.env)) { Copy-Item .env.example .env }

# Apply the schema before first startup (SQLite by default; DATABASE_URL selects PostgreSQL).
& .\.venv\Scripts\python.exe -m alembic upgrade head
# Optional: configure GitHub or server-managed AI credentials in .env.
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

The expected Python version is 3.13. The backend `.env.example` defaults to SQLite and does not require PostgreSQL credentials.

If you prefer activation:

```powershell
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Before starting with the activated environment, run `python -m alembic upgrade head` once.

### API documentation

- Swagger: http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Local Playwright execution

Use a trusted, single-user development machine. JavaScript runs as the worker's OS user and has filesystem and network access. Review every script. Keep the API and frontend on loopback. The worker filters inherited environment variables, but scripts can still read accessible files, including .env. Logs and screenshots can contain sensitive data.

From the repository root, install the pinned Node dependencies and browser. Use a current Node LTS and Python with the backend virtual environment.

```powershell
npm ci
npx playwright install chromium firefox webkit
npm --prefix frontend ci
Set-Location backend
if (!(Test-Path .venv)) { python -m venv .venv }
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

1. In another terminal at the project root run `npm --prefix frontend run dev -- --host 127.0.0.1`. Open http://127.0.0.1:5173, sign in and create a project if needed.
2. Open **Executions → Set up your worker**. Copy the two settings into backend/.env, replacing existing entries. Set PLAYWRIGHT_BASE_URL to the app you want to test for relative navigation. Restart the API.
3. From backend in a separate terminal start exactly one worker with `.\.venv\Scripts\python.exe -m runner.worker`. The API and worker must share the same database. Restart both after configuration changes.
4. Add a requirement and a test case, approve it, then choose **Write script** or generate one with an AI key. Review the draft in Automation, approve it and choose **Run locally**. The starter checks the target home page title. Executions shows live progress and expandable results.
5. Stop with Ctrl+C. Queued work waits until the next worker start. Interrupted runs are marked as errors on restart. Set EXECUTION_RUNNER_ENABLED=false and restart the API to block new runs.

The default overall timeout is 60 seconds (PLAYWRIGHT_TIMEOUT_SECONDS). Playwright's per-test timeout also applies. The worker saves the last 64 KB of output and one failure PNG up to 2 MB. For browser tests, install the root dependencies and Chromium before pytest.

## Testing

The API tests use FastAPI `TestClient` and a fresh SQLite database under pytest's temporary directory for each test. Migration upgrade/downgrade is validated against another temporary SQLite file; tests never use `backend/data/workspace.db`.

```powershell
Set-Location C:\Users\premi\ai-powered-test-automation-platform\backend
& .\.venv\Scripts\python.exe -m pytest -q
```

The current suite covers signup, duplicate registration, login, invalid credentials/tokens, logout invalidation, project and requirement creation, document upload, mocked AI test-case and Playwright script generation, malformed/provider-error handling, approval gating, repository context, draft persistence, and account isolation. Tests mock AI providers and run local Chromium fixtures.

PostgreSQL integration tests are opt-in. Point `TEST_POSTGRESQL_URL` in `.env` at a disposable database whose name begins with `test_`; the fixture refuses other database names and drops its tables before and after the test. Then run the same pytest command. Do not point it at a development or production database.

## Security and Reliability

- Validate all API inputs.
- Enforce project-level authorization.
- Keep API credentials on the backend.
- Protect GitHub credentials.
- Treat repository content as untrusted.
- Isolate Playwright execution.
- Apply execution timeouts and resource limits.
- Record execution and AI workflow errors.

## Development Status

Under active development. The architecture and modules describe the planned backend implementation; individual features will be marked complete as they are implemented.
