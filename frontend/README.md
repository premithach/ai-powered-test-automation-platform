# Frontend — AI-Powered Test Automation Platform

## Current app flows

Run `npm run dev` from this directory with the FastAPI backend running on port 8000. The app starts with account creation/sign-in, persists the bearer session for the browser tab, and offers logout. Signed-in users can create projects, create/edit requirements, upload supported requirement documents, generate and edit test cases, approve cases, draft and edit Playwright scripts, view reports and blocked execution history, connect public GitHub repositories, search indexed source, and use the assistant. Open **AI settings** to switch between Gemini (default), OpenAI, DeepSeek and Ollama. See [provider setup](../backend/README.md#ai-providers).

See [local worker setup](../backend/README.md#local-playwright-execution) for script review and Docker-free execution in Chromium, Firefox and WebKit. Repository connection uses the backend GitHub API and optional `GITHUB_TOKEN`.

React, JavaScript and TypeScript frontend for the AI-Powered Test Automation Platform.

## Overview

The frontend provides the user interface for managing QA projects and interacting with AI-powered testing workflows.

It enables QA engineers to:

- Manage projects and requirements.
- Generate and review AI test cases.
- Explore application source-code insights.
- Generate and edit Playwright scripts.
- Execute automated tests.
- Monitor execution results.
- Investigate failures using AI.
- View testing reports and coverage.

The frontend communicates with the FastAPI backend through REST APIs and AG-UI-compatible streaming workflows.

## Technology Stack

| Area | Technology |
|---|---|
| UI Framework | React |
| Languages | JavaScript and TypeScript |
| Build Tool | Vite |
| Styling | Tailwind CSS |
| UI Components | shadcn/ui |
| AI Client | TanStack AI |
| Agent Protocol | AG-UI |
| Server State | TanStack Query |
| Routing | React Router |
| Forms | React Hook Form |
| Validation | Zod |
| Code Editor | Monaco Editor |
| Charts | Recharts |
| Testing | Vitest, React Testing Library |
| E2E Testing | Playwright |

## Application Structure

```text
frontend/
├── public/
├── src/
│   ├── app/
│   │   ├── router/
│   │   └── providers/
│   ├── components/
│   │   ├── ui/
│   │   └── common/
│   ├── features/
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── projects/
│   │   ├── requirements/
│   │   ├── test-cases/
│   │   ├── repositories/
│   │   ├── ai-assistant/
│   │   ├── automation/
│   │   ├── executions/
│   │   └── reports/
│   ├── hooks/
│   ├── lib/
│   ├── services/
│   │   ├── api/
│   │   └── ai/
│   ├── utils/
│   ├── App.jsx
│   └── main.jsx
├── .env.example
├── package.json
└── README.md
```

## Application Pages

### 1. Authentication

- Login.
- Registration.
- Authentication state.
- Protected routes.

### 2. Dashboard

Display an overview of project testing activity.

- Total requirements.
- Total test cases.
- Test case approval status.
- Latest execution.
- Pass/fail statistics.
- Requirement coverage.

### 3. Project Management

- List projects.
- Create projects.
- Edit project details.
- View project-specific testing information.

### 4. Requirement Management

- Create requirements.
- Upload requirement documents.
- View extracted content.
- Edit requirement details.
- Review AI analysis.
- Identify missing acceptance criteria.

### 5. Test Case Management

- Generate test cases using AI.
- View generated scenarios.
- Filter by category and priority.
- Edit test steps and expected results.
- Approve or reject test cases.
- Regenerate scenarios.

### 6. Repository Explorer

- Connect GitHub repositories.
- View indexing status.
- Explore application insights.
- Ask questions about application code.
- View source references.

### 7. AI Assistant

An interactive assistant for QA workflows.

It will support:

- Requirement analysis.
- Test case generation.
- Application understanding.
- Playwright script generation.
- Failure investigation.
- Multi-step AI workflows.

### 8. Automation

- View generated scripts.
- Edit scripts.
- Validate scripts.
- Review automation code.
- Approve scripts for execution.

### 9. Test Execution

- Start approved test executions.
- View execution status.
- View logs.
- Inspect screenshots.
- View passed and failed tests.
- Access execution history.

### 10. Reports

- Requirement coverage.
- Test case statistics.
- Execution trends.
- Pass/fail reports.
- Failure summaries.

## AI Integration

The frontend will use TanStack AI for AI interaction and AG-UI for agent communication.

These serve different responsibilities:

- **TanStack AI:** Frontend AI client and interaction layer.
- **AG-UI:** Protocol for communication between the frontend and backend AI agents.

The frontend will consume streaming events and update the interface as AI workflows progress.

Examples of events include:

- RUN_STARTED
- TEXT_MESSAGE_START
- TEXT_MESSAGE_CONTENT
- TOOL_CALL_START
- TOOL_CALL_ARGS
- TOOL_CALL_END
- STATE_SNAPSHOT
- RUN_FINISHED
- RUN_ERROR

The UI should support:

- Streaming responses.
- Workflow progress indicators.
- Tool activity.
- Error handling.
- Cancellation where supported.
- Human approval before important actions.

The actual TanStack AI and AG-UI integration will be validated with a small end-to-end streaming implementation before being adopted across all AI features.

## State Management

Different types of application state will be handled separately.

| State | Solution |
|---|---|
| Server/API state | TanStack Query |
| Form state | React Hook Form |
| Form validation | Zod |
| Routing | React Router |
| AI conversation state | TanStack AI |
| Local UI state | React useState |

## API Communication

REST APIs will handle standard application operations.

Examples:

- Authentication.
- Project management.
- Requirement management.
- Test case CRUD.
- Repository management.
- Execution history.
- Reports.

AI-related interactive workflows will use the AG-UI streaming integration.

The frontend will communicate with the backend through the Vite development proxy during local development.

## Local Development Setup

### Prerequisites

- Node.js
- npm
- Running FastAPI backend

### 1. Navigate to frontend

```bash
cd frontend
```

### 2. Install dependencies

```bash
npm install
```

### 3. Configure environment variables

Create `.env` based on `.env.example`.

Example:

```env
VITE_API_BASE_URL=/api
```

Never store private API keys or backend secrets in frontend environment variables.

### 4. Start the development server

```bash
npm run dev
```

The frontend will be available at:

http://localhost:5173

The backend will run separately at:

http://localhost:8000

## Testing

Frontend testing will use:

- Vitest for unit tests.
- React Testing Library for component tests.
- Playwright for end-to-end testing.

Important flows to cover:

- Authentication.
- Project creation.
- Requirement submission.
- AI test case generation.
- Test case approval.
- Script generation and editing.
- Execution monitoring.
- Failure investigation.

## UI Engineering Principles

- Keep components small and reusable.
- Organize code by product feature.
- Separate API calls from UI components.
- Handle loading, empty, success and error states.
- Use accessible UI elements.
- Keep AI workflows understandable and transparent.
- Never assume an AI-generated result is correct without validation.
- Keep sensitive credentials out of frontend code.

## Development Status

Under active development. This README describes the planned frontend architecture and functionality. Features will be marked complete as implementation progresses.
