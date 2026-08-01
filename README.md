# AI Help Desk Agent

A portfolio-ready IT service desk MVP that combines trackable support tickets with
AI-assisted triage and troubleshooting. The application is being built in small,
explainable phases so its security and business rules remain easy to understand.

Phase 1 establishes the full-stack foundation. Authentication, ticket persistence, and
AI calls are intentionally not represented as finished features yet; their routes are
visible in the frontend as clearly labeled previews.

## Architecture

```mermaid
flowchart LR
    B["Browser"] --> R["React / TypeScript / Vite"]
    R -->|"REST / JSON"| F["FastAPI"]
    F -->|"SQLAlchemy + psycopg"| P[("PostgreSQL")]
    F -. "Phase 4" .-> O["OpenAI or mock AI"]
```

- **Frontend:** React, TypeScript, Vite, React Router, and standard CSS.
- **Backend:** Python 3.12, FastAPI, Pydantic settings, SQLAlchemy, and Alembic.
- **Database:** PostgreSQL 17 in Docker Compose.
- **Boundaries:** The frontend calls only FastAPI. Secrets, authorization, database
  queries, and future OpenAI calls stay in the backend.

The complete decisions, entity relationships, and task checklist are in
[`docs/PROJECT_PLAN.md`](docs/PROJECT_PLAN.md).

## Prerequisites

The recommended setup uses Docker Desktop with Docker Compose v2 and Git.

For a non-Docker frontend workflow, install a Vite-compatible Node.js release and pnpm.
For a non-Docker backend workflow, install Python 3.12 and PostgreSQL. Docker is simpler
because it supplies all three application services with matching versions.

## Start the complete application

1. Create the local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

2. In `.env`, replace the development password and `JWT_SECRET_KEY`. Keep `AI_MODE=mock`.

3. Build and start the services:

   ```powershell
   docker compose up --build
   ```

4. Open:

   - Frontend: <http://localhost:5173>
   - FastAPI documentation: <http://localhost:8000/docs>
   - API liveness: <http://localhost:8000/api/v1/health>
   - API/database readiness: <http://localhost:8000/api/v1/health/ready>

5. Stop the services without deleting database data:

   ```powershell
   docker compose down
   ```

To delete the local database volume as well, use `docker compose down --volumes`. This is
destructive and should only be used when the development data is no longer needed.

## Run services without Docker

### Backend

From the repository root:

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/Activate.ps1
python -m pip install -r backend/requirements.txt
$env:DATABASE_URL = "postgresql+psycopg://helpdesk:your-password@localhost:5432/helpdesk"
python -m uvicorn app.main:app --app-dir backend --reload
```

The liveness endpoint works as soon as FastAPI starts. The readiness endpoint requires a
running PostgreSQL database with the configured credentials.

### Frontend

```powershell
Set-Location frontend
pnpm install
pnpm dev
```

## Verification commands

```powershell
# Backend tests
python -m pytest backend/tests

# Frontend static checks and production build
Set-Location frontend
pnpm lint
pnpm build

# Compose interpolation and syntax
Set-Location ..
docker compose config
```

The `/api/v1/health` endpoint is a process liveness check. `/api/v1/health/ready` executes
`SELECT 1`, so it verifies that FastAPI can actually reach PostgreSQL.

## Repository structure

```text
.
├── backend/
│   ├── alembic/                 # Database migration environment
│   ├── app/
│   │   ├── api/                 # Versioned HTTP routes
│   │   ├── core/                # Environment configuration
│   │   ├── db/                  # SQLAlchemy base and sessions
│   │   ├── models/              # Persistent entities (Phases 2–4)
│   │   ├── repositories/        # Focused database queries
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── services/            # Business logic and AI integration
│   │   └── main.py              # FastAPI application entry point
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Typed HTTP client
│   │   ├── components/          # Shared UI
│   │   ├── pages/               # Route-level screens
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── Dockerfile
│   └── package.json
├── docs/PROJECT_PLAN.md
├── .env.example
└── docker-compose.yml
```

## Security baseline

- `.env` and local secret files are ignored by Git.
- The future OpenAI key stays server-side; the frontend receives only API results.
- CORS explicitly permits the local frontend origin rather than using a wildcard.
- Database access is isolated behind API routes and repository functions.
- Phase 2 will enforce JWT authentication and role/ownership rules in FastAPI.
- Logs must never include passwords, access tokens, API keys, or authorization headers.

## Development phases and suggested commits

1. Phase 1: `chore: scaffold full-stack help desk application`
2. Phase 2: `feat: add user authentication and roles`
3. Phase 3: `feat: implement ticket management`
4. Phase 4: `feat: add AI ticket triage`
5. Phase 5: `test: add authorization and ticket tests`

## Future improvements

After the MVP is complete: attachments, password reset, email notifications, SLAs,
knowledge-base retrieval, analytics, real-time updates, third-party messaging, and
multi-tenant organizations. These are deliberately excluded from the initial scope.

## Screenshots

Verified application screenshots will be added in Phase 5 after the interactive features
are complete, so the README does not present placeholder screens as finished behavior.

