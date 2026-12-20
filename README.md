# AI-Powered Test Automation Platform

An AI-powered QA engineering platform that helps teams transform software requirements into structured test cases, executable Playwright scripts, and actionable test execution insights.

[Run Playwright locally](backend/README.md#local-playwright-execution) with Node and a Python worker using Chromium, Firefox or WebKit.

See the [current requirements audit](docs/requirements-audit.md) for available features, required setup, test commands and release limitations.

## Overview

Software testing involves more than just executing test cases. QA engineers need to understand requirements, identify different testing scenarios, write test cases, create automation scripts, execute tests and investigate failures.

These activities often require significant manual effort and switching between multiple tools.

The **AI-Powered Test Automation Platform** aims to simplify this process by bringing the complete testing workflow into one platform.

It uses AI to understand software requirements, generate test cases, understand application source code, create Playwright automation scripts and investigate test execution failures.

The platform acts as an intelligent assistant for QA engineers. It automates repetitive tasks while allowing QA engineers to review, modify and approve AI-generated outputs before important actions are performed.

## Problem Statement

There is a gap between understanding software requirements and converting them into reliable automated tests.

Consider the following requirement:

> A registered user should be able to log in using valid email and password credentials.

To test this requirement, a QA engineer typically needs to:

- Understand the requirement and its acceptance criteria.
- Identify positive and negative testing scenarios.
- Consider boundary conditions and edge cases.
- Write detailed test cases with steps and expected results.
- Explore the application to identify relevant UI elements.
- Write Playwright scripts to automate the test cases.
- Execute the scripts and collect test results.
- Investigate failures using logs, screenshots and application behavior.

This process can be repetitive and time-consuming, especially when dealing with large applications and frequently changing requirements.

Existing testing workflows also make it difficult to maintain traceability between requirements, test cases, automation scripts and execution results.

### Our Solution

The platform brings these activities together through an AI-assisted testing workflow.

It helps QA engineers move from a software requirement to an executable automated test without manually performing every intermediate task.

## How It Works

The platform follows an end-to-end testing workflow:

**Requirement → AI Analysis → Test Case Generation → QA Review → Application Understanding → Script Generation → Script Validation → Test Execution → Failure Analysis → Reports**

- **Requirement Analysis:** Understand requirements, acceptance criteria and business rules. Identify missing or ambiguous information.
- **Test Case Generation:** Generate structured test cases covering positive, negative, boundary and edge-case scenarios.
- **QA Review:** Allow QA engineers to review, edit, approve, reject or regenerate test cases.
- **Application Understanding:** Analyze the connected application's source code to understand components, functions, API integrations and UI behavior.
- **Script Generation:** Convert approved test cases into Playwright automation scripts using application context.
- **Script Validation:** Validate generated scripts before execution and allow QA engineers to make changes.
- **Test Execution:** Execute approved scripts in isolated environments and collect execution results.
- **Failure Analysis:** Use AI to investigate failures based on logs, screenshots, stack traces and application source code.
- **Reporting:** Present execution results, requirement coverage and testing insights.

## Core Functionalities

### 1. Project Management

Manage testing activities through independent QA projects.

- Create and manage projects.
- Maintain project-specific requirements, repositories and test cases.
- Keep project data isolated.
- Track testing activity within each project.

### 2. Requirement Management

Create and manage software requirements that serve as the starting point for testing.

- Create requirements manually.
- Upload requirement documents such as PDF files.
- Extract and process document content.
- Maintain acceptance criteria, business rules and expected outcomes.
- Identify missing, unclear or ambiguous information.
- Review and edit extracted requirement details.

### 3. AI-Powered Requirement Analysis

Use AI to understand requirements before generating test cases.

- Analyze requirement descriptions and acceptance criteria.
- Identify business rules and important conditions.
- Detect missing information and ambiguities.
- Suggest clarification questions.
- Identify potential testing areas.
- Produce structured requirement analysis.

This helps QA engineers understand what needs to be tested before creating test cases.

### 4. AI-Powered Test Case Generation

Generate detailed test cases directly from analyzed requirements.

The AI should consider different testing scenarios:

- Positive scenarios.
- Negative scenarios.
- Boundary conditions.
- Edge cases.
- Edge-edge cases.

Each test case includes:

- Scenario name and description.
- Preconditions.
- Test steps.
- Test data.
- Expected results.
- Priority and category.
- Associated requirement.

QA engineers can edit, approve, reject and regenerate test cases.

The platform also maintains traceability between requirements and their associated test cases.

### 5. Application Understanding

Connect a GitHub repository to provide AI with the context of the application being tested.

- Retrieve application source code.
- Index relevant source files.
- Search for components, functions and application logic.
- Understand UI behavior and API integrations.
- Answer questions about application implementation.
- Provide relevant source-code references.

The platform uses source-code retrieval to provide relevant application context to AI workflows.

This helps generate automation scripts based on the actual application implementation rather than relying entirely on assumptions.

### 6. Playwright Automation Script Generation

Convert approved test cases into executable Playwright scripts.

- Generate Playwright test scripts from approved test cases.
- Identify appropriate selectors using available application context.
- Generate browser interactions and assertions.
- Follow existing project conventions where available.
- Allow QA engineers to edit generated scripts.
- Validate scripts before execution.

Generated scripts remain reviewable and require QA approval before execution.

### 7. Automated Test Execution

Execute approved Playwright scripts and collect detailed execution information.

- Execute automated test cases.
- Track execution status: queued, running, passed, failed or cancelled.
- Capture screenshots during execution.
- Collect execution logs and stack traces.
- Capture browser console and network errors.
- View individual test results.
- Maintain execution history.
- Generate execution reports.

Test scripts execute in isolated environments to protect the main application and prevent untrusted generated code from accessing backend resources.

### 8. AI-Powered Failure Analysis

Help QA engineers investigate failed test executions using AI.

The analysis considers:

- Error messages.
- Stack traces.
- Execution logs.
- Screenshots.
- Browser console errors.
- Network failures.
- Generated automation scripts.
- Relevant application source code.

The AI provides:

- Possible failure causes.
- Supporting evidence.
- Relevant application code references.
- Suggested investigation steps.
- Confidence and uncertainty indicators.

The platform distinguishes confirmed evidence from possible explanations instead of presenting assumptions as facts.

### 9. QA Dashboard and Reports

Provide a centralized view of project testing activity.

- Total requirements.
- Total test cases.
- Approved and pending test cases.
- Manual and automated test cases.
- Requirement-to-test-case coverage.
- Latest execution results.
- Pass/fail trends.
- Failed test investigations.
- Execution history.

This helps QA engineers understand testing progress and identify areas that need attention.

### 10. AI QA Assistant

Provide an interactive AI assistant that helps QA engineers perform testing activities through natural language.

Examples:

- Analyze a software requirement.
- Generate test cases for a requirement.
- Explain application behavior.
- Find relevant application components.
- Generate automation scripts.
- Investigate failed test executions.
- Suggest additional test scenarios.

The assistant supports real-time response streaming and controlled multi-step workflows.

Important actions, such as approving generated scripts and starting test executions, remain under QA engineer control.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, JavaScript, TypeScript, Vite |
| UI | Tailwind CSS, shadcn/ui |
| AI Client | TanStack AI |
| Agent Communication | AG-UI |
| API State Management | TanStack Query |
| Backend | Python, FastAPI |
| Data Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Vector Search | pgvector |
| LLM Integration | Gemini, OpenAI, DeepSeek or Ollama |
| Browser Automation | Playwright |
| Background Processing | Celery, Redis |
| Repository Integration | GitHub API |
| Frontend Testing | Vitest, React Testing Library |
| Backend Testing | Pytest |
| End-to-End Testing | Playwright |

## Key Engineering Principles

- **Human-in-the-loop:** QA engineers review and approve AI-generated test cases and scripts before execution.
- **Structured AI outputs:** Validate AI-generated data before using it in application workflows.
- **Application-aware generation:** Use actual application context to reduce incorrect assumptions during test generation.
- **Execution isolation:** Never execute untrusted generated scripts inside the main backend process.
- **Traceability:** Maintain relationships between requirements, test cases, scripts and execution results.
- **Evidence-based analysis:** Support AI failure investigations with execution evidence and relevant source-code references.
- **Security:** Protect user data, repository credentials and execution environments.
- **Maintainability:** Keep the implementation modular and avoid unnecessary architectural complexity.

## Project Structure

```text
ai-powered-test-automation-platform/
├── frontend/
│   └── README.md
├── backend/
│   └── README.md
├── docs/
├── README.md
└── .gitignore
```

For implementation-specific documentation:

- [Frontend Documentation](./frontend/README.md)
- [Backend Documentation](./backend/README.md)

## Project Status

Currently under active development.

This is a portfolio project focused on demonstrating full-stack engineering, practical AI integration, requirement-driven test automation, application understanding and browser automation.

The functionalities described in this README represent the intended product capabilities. They are being implemented incrementally.

## License

No open-source license has been assigned yet.
