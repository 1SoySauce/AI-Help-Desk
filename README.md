# AI Help Desk Agent

A portfolio-ready, full-stack help desk platform where employees submit and track IT
tickets, administrators manage the support workflow, and a privacy-conscious AI assistant
provides structured Tier 1 troubleshooting.

> Live demo: **deployment pending** — add the Vercel URL here after completing
> [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).
>
> Repository: **add the public GitHub URL here after publication**.

## The business problem

Small support teams need one secure place to receive requests, preserve the conversation,
surface issues that need human attention, and provide consistent first-line guidance. This
project demonstrates that workflow without allowing the AI provider—or the browser—to become
the authorization boundary.

## Highlights

- Employee registration, login, logout, current-user loading, and owner-scoped ticket access
- Administrator-only queue, workflow updates, escalation, comments, AI review, and permanent
  ticket deletion
- Accessible destructive confirmation with processing, success, and failure states
- HttpOnly JWT cookie authentication plus Bearer-token support for API clients
- Explicit `mock` or `openai` AI modes; live failures never become fake successful responses
- OpenAI Responses API, strict structured output, `store: false`, timeouts, and output validation
- Ticket and approved-knowledge redaction before provider calls
- Per-ticket cooldown/attempt limits and a per-user daily AI ceiling
- PostgreSQL, SQLAlchemy relationships, Alembic migrations, conservative connection pooling
- React/TypeScript/Vite frontend with responsive loading, empty, error, and offline states
- Repeatable Docker development, Vercel frontend, Render backend, and Neon PostgreSQL setup
- Idempotent production bootstrap for reserved demo accounts plus an explicit synthetic-data reset
- Backend and frontend automated tests covering security, database, AI, and UI behavior

## Screenshots

Add final screenshots after the hosted demo is deployed:

| View | Placeholder |
|---|---|
| Employee ticket dashboard | `docs/screenshots/employee-dashboard.png` |
| Ticket details and AI response | `docs/screenshots/ticket-detail.png` |
| Administrator queue | `docs/screenshots/admin-dashboard.png` |
| Permanent deletion confirmation | `docs/screenshots/delete-confirmation.png` |

## Technology

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, Vitest, Testing Library |
| Backend | FastAPI, Python 3.12, Pydantic Settings, Uvicorn |
| Data | PostgreSQL, SQLAlchemy 2, Alembic, psycopg 3 |
| Authentication | Argon2 password hashing, signed JWT, HttpOnly cookies, Bearer tokens |
| AI | OpenAI Responses API or deterministic offline mock provider |
| Delivery | Docker Compose, Vercel, Render, Neon |

## Architecture

```mermaid
flowchart LR
    U["Employee or administrator"] --> V["Vercel React SPA"]
    V -->|"same-origin /api/v1 request"| W["Vercel external rewrite"]
    W -->|"HTTPS + HttpOnly cookie"| R["Render FastAPI service"]
    R -->|"SQLAlchemy + TLS"| N[("Neon PostgreSQL")]
    R -->|"sanitized ticket + approved excerpts"| O["OpenAI Responses API"]
    R -->|"AI_MODE=mock"| M["Deterministic offline provider"]
```

The browser never receives `OPENAI_API_KEY` or database credentials. FastAPI rechecks
authentication, roles, and ticket ownership on every request. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
[`docs/DATABASE.md`](docs/DATABASE.md) for the detailed data flow and relationship graph.

## Administrator ticket deletion

`DELETE /api/v1/admin/tickets/{ticket_id}` requires a valid administrator identity. It returns
`401` without authentication, `403` for an employee, and `404` for a missing ticket. The route
deletes the ticket inside a SQLAlchemy transaction and rolls back on database failure.

Ticket-owned comments, AI responses, response-source links, administrator AI reviews, and AI
generation audits are removed. Shared users and knowledge articles remain. The UI exposes this
action only inside the administrator ticket view and requires a modal confirmation that names
the ticket number and title.

## AI privacy and reliability

- `AI_MODE=mock` makes no network call and is suitable for local development or a no-cost demo.
- `AI_MODE=openai` requires server-side `OPENAI_API_KEY` and `OPENAI_MODEL` at startup.
- Production requires an explicit AI mode; it cannot silently fall back to mock mode.
- Only ticket title/description and short active, administrator-approved knowledge excerpts are
  eligible for the provider request.
- Passwords, common keys/tokens, JWTs, connection strings, and private-key blocks are redacted.
- The request uses strict JSON Schema output and disables provider storage.
- Provider authentication, quota, rate-limit, timeout, transport, refusal, incomplete, invalid
  output, and persistence failures are categorized without logging ticket bodies or secrets.
- AI records are separate from human comments and cannot clear an administrator escalation.

## Local setup

### Docker Compose

1. Copy `.env.example` to `.env`.
2. Replace the local database password and JWT placeholder. Keep `AI_MODE=mock` initially.
3. Start the stack:

```powershell
docker compose up --build
```

4. Open `http://localhost:5173`; the API health endpoint is
   `http://localhost:8000/api/v1/health`.
5. Stop with `docker compose down`. Add `-v` only when intentionally deleting the local database.

The backend container waits for PostgreSQL, applies `alembic upgrade head`, then starts Uvicorn.

### Without Docker

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/Activate.ps1
python -m pip install -r backend/requirements-dev.txt
$env:DATABASE_URL = "postgresql+psycopg://helpdesk:local-password@localhost:5432/helpdesk"
$env:JWT_SECRET_KEY = "generate-a-local-secret-of-at-least-32-characters"
$env:AI_MODE = "mock"
Set-Location backend
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

In another terminal:

```powershell
Set-Location frontend
pnpm install --frozen-lockfile
pnpm dev
```

Create a local administrator through the normal account model:

```powershell
Set-Location backend
python -m app.cli create-admin --email admin@example.com --name "Local Administrator"
```

## Environment variables

`.env` and `*.env.local` are ignored. `.env.example` contains placeholders only.

| Variable | Purpose |
|---|---|
| `ENVIRONMENT` | `development`, `testing`, or `production` |
| `DATABASE_URL` | Restricted PostgreSQL application connection used by FastAPI and account sync |
| `MIGRATION_DATABASE_URL` | Owner/migrator connection supplied only to the production CI migration job |
| `FRONTEND_URL` | Canonical frontend origin |
| `CORS_ORIGINS` | JSON list of explicit browser origins |
| `TRUSTED_HOSTS` | JSON host allow-list |
| `JWT_SECRET_KEY` | JWT signing secret; production requires 48+ non-placeholder characters |
| `AUTH_COOKIE_SECURE` | Must be `true` in production |
| `AUTH_COOKIE_SAMESITE` | `lax`, `strict`, or `none`; the deployment uses `lax` |
| `ALLOW_PUBLIC_REGISTRATION` | Disable for a fixed-account public demo |
| `AI_MODE` | Explicitly `mock` or `openai` |
| `OPENAI_API_KEY` | Backend-only provider credential |
| `OPENAI_MODEL` | Responses API model used in live mode |
| `DEMO_EMPLOYEE_PASSWORD` | Environment-only password for the reserved demo employee |
| `DEMO_ADMIN_PASSWORD` | Environment-only password for the reserved demo administrator |
| `AI_MAX_ATTEMPTS_PER_TICKET` | Per-ticket credit/abuse ceiling |
| `AI_MAX_REQUESTS_PER_USER_PER_DAY` | Cross-ticket daily user ceiling |
| `VITE_API_URL` | Optional public API URL override; leave unset on Vercel |
| `VITE_PUBLIC_REGISTRATION` | Public UI flag; set `false` for the recruiter demo |

All supported names and safe defaults are in [`.env.example`](.env.example).

## Testing

```powershell
# backend/
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m alembic upgrade head --sql

# frontend/
pnpm test
pnpm lint
pnpm build

# repository root
docker compose config --quiet
```

Automated tests never make a paid OpenAI call. Live-mode tests replace the provider boundary.

## Deployment

Selected architecture:

- **Frontend:** Vercel Vite project with SPA fallback and `/api/v1` external rewrite
- **Backend:** Render Python web service using [`render.yaml`](render.yaml)
- **Database:** persistent Neon PostgreSQL over TLS; persistent paid Render PostgreSQL is an
  alternative. Production separates the restricted application role from the migration owner.
- **AI:** OpenAI API from FastAPI only, with `AI_MODE=openai` in production

The exact account-console values, CI migration gate, order of operations, verification checks,
backup steps, and hostname substitution are in
[`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

## Demo accounts and data

The production deployment reserves two synthetic identities:

| Role | Email |
|---|---|
| Employee | `demo.employee@example.com` |
| Administrator | `demo.admin@example.com` |

Enter `DEMO_EMPLOYEE_PASSWORD` and `DEMO_ADMIN_PASSWORD` only in Render's Environment page. The
production workflow applies migrations with an isolated owner credential before it triggers
Render. On every Render start, `scripts/start.sh` then runs the idempotent account-only command:

```text
python -m app.cli sync-demo-accounts
```

This sync creates or updates only those two reserved accounts, including their roles, active state,
and password hashes. It does not create duplicates, delete tickets, seed sample data, or alter any
other user. Do not assign the reserved email addresses to real users. GitHub confirms migration
and permission-isolation success, while Render confirms account-sync success; neither displays
environment values.

The larger synthetic dataset remains an optional, deliberate reset. From a trusted local
environment with the intended database and demo password variables configured, run this from
`backend/`:

```powershell
python -m app.cli seed-demo --reset
```

That command replaces only the reserved demo accounts' tickets and the demo knowledge article.
It is not part of routine deployment and does not require Render Shell access.

## Security decisions

- Argon2 password hashes; no default administrator or universal password
- Short-lived JWT with HttpOnly, Secure, SameSite cookie in production
- Same-origin Vercel proxy design avoids browser cross-site cookie handling
- Explicit CORS origins and trusted hosts; production debug/docs disabled
- Request-size limit and standard security headers
- Pydantic request models reject unexpected AI/review fields where sensitive
- SQLAlchemy parameterization instead of string-built SQL
- Ownership checks return non-enumerating `404` responses
- Secrets are environment-only and provider failures are logged without request content

See [`docs/SECURITY.md`](docs/SECURITY.md) for the audit and residual risks.

## Known limitations

- No password reset, email verification, MFA, refresh tokens, or token revocation list
- No attachments, assignment, notifications, pagination, or full event-sourcing audit log
- Login and registration do not yet use a distributed rate-limit store; Render/Vercel edge
  controls should complement application limits for a heavily promoted public demo
- The free Render service can cold-start; startup account synchronization still assumes one instance,
  while production migrations are serialized by the protected deployment workflow
- The Vercel rewrite contains the expected Render service hostname and must be updated if Render
  assigns a suffixed hostname
- Keyword knowledge retrieval is intentionally small-scale, not semantic/vector search
- Deployment, browser smoke tests, screenshots, backups, and one real OpenAI request require the
  owner's external accounts and credentials and are not claimed complete here

## Future improvements

Add password recovery/MFA, Redis-backed rate limiting, assignment and queue pagination, an
append-only workflow event log, notification delivery, semantic retrieval evaluation, and
browser end-to-end coverage against preview deployments.

## Portfolio summary

Developed a full-stack AI-assisted help desk platform using React, FastAPI, PostgreSQL, Docker,
and the OpenAI Responses API. Implemented secure authentication, role-based authorization,
ticket workflows, privacy-aware structured AI guidance, permanent administrator cleanup,
database migrations, automated testing, synthetic demo restoration, and repeatable Vercel,
Render, and hosted PostgreSQL deployment configuration.
