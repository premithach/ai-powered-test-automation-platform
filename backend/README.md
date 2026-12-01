# Backend — AI-Powered Test Automation Platform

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
| AI Integration | OpenAI API |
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
- **Integrations:** OpenAI, GitHub and external services.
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

Coordinate execution using isolated Playwright runner environments.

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

## Database

PostgreSQL will store application data.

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

pgvector will store and retrieve source-code embeddings.

## Local Development Setup

### Prerequisites

- Python 3.13
- PostgreSQL
- Git
- OpenAI API key

Redis and other services will be introduced when background processing is implemented.

### 1. Navigate to the backend

```bash
cd backend
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file based on `.env.example`.

Example:

```env
APP_ENV=development
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/test_automation
OPENAI_API_KEY=your_api_key
REDIS_URL=redis://localhost:6379/0
```

Do not commit `.env` or actual credentials.

### 6. Start the development server

```bash
uvicorn app.main:app --reload --port 8000
```

### 7. API documentation

- Swagger: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Testing

Backend tests will use Pytest.

```bash
pytest
```

Testing will cover:

- API validation.
- Business logic.
- Database operations.
- Authorization and data isolation.
- AI output validation.
- Background jobs.
- Execution orchestration.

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