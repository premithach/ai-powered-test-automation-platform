# Testflow requirements audit

This checkout implements local and hosted QA workspaces with limited report sharing. It keeps Gemini as the default and uses a separate Docker-free Playwright worker. Do not expose it as a public runner for untrusted scripts.

## Functional coverage

| IDs | Available | Limits and remaining work |
| --- | --- | --- |
| AUTH-01–04 | Registration, login, logout, session restoration, display name, password change, single-use recovery code with session revocation | Generate a code in Workspace settings before losing access. No email delivery or identity verification service. |
| PROJ-01–04 | Create, list, edit, archive and restore in Workspace settings. Share counts with another registered account and revoke access. | Shared is a read-only coverage summary. No collaborative editing, invitation email or organization administration. Legacy DELETE permanently removes a project. |
| REQ-01–08 | Manual entry, PDF, Markdown, DOCX and text extraction, original file download on new uploads, editable rules, criteria, preconditions and outcomes, previous versions with comparison and restore, confirmed deletion, AI analysis | Historical uploads have only extracted text. Structured AI suggestions are advisory. Extracted description is limited to 20,000 characters. |
| TC-01–12 | Positive, negative, boundary and edge cases, steps, priority, severity, test data, approval, rejection, individual regeneration with preview, normalized title deduplication and CSV export | Combined edges are requested within the edge category. Deduplication uses titles. Criterion-level links and batch regeneration remain open. |
| APP-01–10 | GitHub device flow for public accounts, owner-scoped server token for private access, repository chooser, filtered snapshots, transactional refresh, keyword and local semantic search, opt-in source context in chat | No full gitignore interpreter, branch UI, durable background indexing or complete large-repository indexing. Public snapshots cover up to 45 supported files, authenticated snapshots up to 100. Refresh consumes GitHub quota. |
| PW-01–10 | Generate browser, fixture, page-object or API drafts using indexed examples. TypeScript editor, syntax check, human approval and invalidation on edits | Syntax and heuristic checks cannot verify live selectors, safety, correctness or complete type compatibility. Fixtures and page objects are generated in the same test module. |
| RUN-01–10 | Chromium, Firefox and WebKit selection, queued jobs, status, counts, duration, console and network diagnostics, screenshots, logs, cancellation, JSON reports | Optional video and trace capture. No production sandbox, strict network allowlist or per-job CPU and memory quotas. Cancellation cannot undo side effects. |
| FAIL-01–08 | AI review of error, summary, logs and current case. Optional screenshot, saved script and matched source. Saved classification, evidence, uncertainty, investigation and conditional fix | Use a vision-capable model for images. Old runs may lack a script snapshot. Selector fixes can be applied as drafts for renewed approval. |
| Analytics | Mapping, uncovered requirements, drafts, automation counts, history, run outcomes over 14 active days, prioritized regression checks, provider activity | Coverage counts linked cases including drafts. It is not line coverage. Recommendations use deterministic rules. Token totals only include provider-reported counts since tracking began. |
| AI workflows | TanStack AI client, AG-UI text events over SSE, provider switching, source references, explicit human checkpoints | Single-turn chat. No durable conversation replay, streaming structured generation, multi-agent orchestration, approval tools or complete evaluation dashboard. |
| Delivery | Docker-free GitHub Actions checks and frontend build artifact | Render follows main. GitHub execution requires an approved owner and dispatch credentials. |

## Running suites

Test suites stores up to 30 groups per project. Select up to three approved scripts, set a browser and optional retries, then save and run. Define Dev, QA, UAT and Production base URLs in Environments. Use relative paths or TEST_BASE_URL in scripts. Absolute URLs stay fixed. Only run trusted scripts. A retry repeats side effects.

Hosted runs require TESTFLOW_ACTIONS_OWNER and TESTFLOW_ACTIONS_TOKEN with Actions write access for this repository. The GitHub workflow checks for daily suites at minute 17 of each UTC hour. Local workers check once per minute. The first eligible check on or after the selected hour queues a suite once per UTC day, including today. Unavailable capacity defers a suite to a later check. The scheduler has no catch-up for previous days. Set Manual only to disable a schedule.

Video and trace recording is opt-in. Executions retains one WebM and one Playwright trace ZIP per run, each up to 4 MB, alongside the screenshot. Treat all recordings as sensitive and monitor database capacity. Open the ZIP locally with npx playwright show-trace path/to/file.zip. A recovered retry is marked flaky. Viewer access shares coverage counts. Analyst access adds execution totals. Only the owner can retrieve evidence and make changes.

Failure alerts are disabled until configured and explicitly selected on Test suites → Notifications. Set SLACK_WEBHOOK_URL for Slack. Use SMTP_HOST, SMTP_PORT (default 587), SMTP_FROM, TESTFLOW_NOTIFY_TO and optional SMTP_USER and SMTP_PASSWORD for STARTTLS. For Jira Cloud set JIRA_SITE to the HTTPS origin and provide JIRA_EMAIL, JIRA_TOKEN and JIRA_PROJECT. Each enabled channel receives a run reference and status when a worker reports failure. No logs are included.

Use Connect GitHub → Private repository access for a separate fine-grained Contents read token restricted to selected repositories. The app encrypts the token under the account. The workflow dispatch token is separate.

## Local setup

- Install root and frontend dependencies with npm ci and npm ci --prefix frontend. The root TypeScript compiler parses submitted drafts. Monaco loads only when opening the editor.
- From backend, install requirements.txt in the project environment, run python -m alembic upgrade head, then python download_embeddings.py for the local quantized MiniLM model. The model stays under ignored backend/data/minilm. Use npx playwright install chromium firefox webkit from the root for all engines.
- To browse GitHub repositories, configure GITHUB_CLIENT_ID for a device-flow enabled GitHub OAuth application and choose Link GitHub. Unlink removes the local credential only. Revoke remote access in GitHub as needed. Alternatively set GITHUB_USER_ID and a read-only GITHUB_TOKEN for one owner in backend/.env. OAuth here requests public access.
- Search computes vectors lazily for up to six overlapping excerpts per file across up to 200 selected files, then caches the vectors as JSON. SQLite uses local cosine similarity. PostgreSQL can use vector distance if the vector extension is installed. The extension path has not been verified. This is not an indexed vector database.
- Source excerpts in chat require opt-in. Script generation can send indexed examples. Investigation includes selected evidence and log excerpts. Check all inputs for sensitive information. Filtering and redaction are best effort. Reports include logs.
- Worker directories are temporary and the child environment is filtered, but tests run with your operating system permissions. Run only trusted scripts. A separate locked-down execution host would be required before accepting untrusted code.
- Changing a password invalidates any previous recovery code. The replacement is shown only once and stored as a hash. Save it offline. Workspace settings → Archives restores hidden projects. Sharing grants aggregate counts only.

## Verification

Run npm test --prefix frontend, npm run lint --prefix frontend and npm run build --prefix frontend. With Vite running at 127.0.0.1:5173 use npx playwright test workspace.spec.js journey.spec.js --workers=1. The journey starts a temporary API on port 8467, uses a disposable SQLite database, simulates AI generation and executes a fixed Playwright test. Set TEST_PYTHON to the backend interpreter if not using backend/.venv.

From backend, run python -m pytest -q with TEST_ALL_BROWSERS=1. PostgreSQL tests require TEST_POSTGRESQL_URL pointing to an empty disposable database whose name starts with test_. The test migrates up and down. AI and GitHub responses are simulated to protect quota and accounts. Live external authorization, provider behavior and public deployment are separate acceptance checks.
