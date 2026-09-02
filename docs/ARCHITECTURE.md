# Architecture

## Boundaries

```mermaid
flowchart TB
    B["React browser client"] -->|"relative /api/v1 + credentials include"| P["Vercel rewrite"]
    P --> A["FastAPI routes and dependencies"]
    A --> Z["Authentication / role / ownership checks"]
    Z --> S["SQLAlchemy service and repository layer"]
    S --> D[("PostgreSQL")]
    A --> R["Redaction + approved knowledge retrieval"]
    R --> O["OpenAI Responses API or deterministic mock"]
    O --> V["Strict Pydantic output validation"]
    V --> D
```

- React owns presentation and convenience route guards, never authorization.
- FastAPI is the security boundary. Dependencies validate JWT identity and administrator role;
  employee ticket reads compare `creator_id` and return non-enumerating `404` responses.
- SQLAlchemy creates one shared application engine and one session per request. Hosted PostgreSQL
  connections use pre-ping, bounded pools, TLS, and the restricted role in `DATABASE_URL`.
- Alembic is the only production schema-change path. A GitHub production environment supplies its
  isolated owner credential in `MIGRATION_DATABASE_URL`, runs migrations, and triggers Render only
  after success. The Render web process never receives that credential. Its application role has
  data access but no schema creation, database creation, role creation, replication, superuser, or
  row-security bypass privileges.

## Authentication flow

1. Login verifies an Argon2 hash using a dummy hash for nonexistent accounts.
2. The API signs a short-lived JWT containing the user ID and role.
3. Browsers receive the token in an HttpOnly, Secure, SameSite cookie; API clients may use the
   returned Bearer token.
4. The Vercel rewrite keeps browser requests same-origin. React never stores the token.
5. Every protected backend request loads the active user from PostgreSQL.

## Ticket and AI flow

1. An employee submits validated title, description, category, and priority fields.
2. An AI request atomically reserves that ticket after cooldown, per-ticket, concurrency, and
   daily-user checks.
3. Redaction removes common secrets and truncates inputs to bounded sizes.
4. Retrieval selects only active, administrator-approved knowledge and sends short excerpts.
5. Mock mode returns deterministic guidance without a network call. OpenAI mode calls the
   Responses API with strict JSON Schema and provider storage disabled.
6. Pydantic validates every output field before persistence.
7. Deterministic escalation rules and administrator decisions can add/preserve human attention;
   AI cannot clear administrator escalation.
8. Responses, source links, and safe generation metadata are stored separately from comments.

## Failure behavior

- Live provider failures never return a mock answer.
- Provider/persistence failures create safe audit metadata, clear the in-progress reservation,
  request human attention, and return a controlled error.
- Database changes commit as transactions; deletion and AI persistence paths explicitly roll
  back on SQLAlchemy failures.
- Production disables debug tracebacks and interactive API docs.

## Deployment request sequence

```mermaid
sequenceDiagram
    participant Browser
    participant Vercel
    participant Render
    participant Neon
    Browser->>Vercel: POST /api/v1/auth/login
    Vercel->>Render: external rewrite over HTTPS
    Render->>Neon: verify user
    Neon-->>Render: user/password hash
    Render-->>Vercel: Set-Cookie HttpOnly; Secure; SameSite=Lax
    Vercel-->>Browser: same-origin response
    Browser->>Vercel: GET /api/v1/auth/me + cookie
    Vercel->>Render: proxied authenticated request
    Render->>Neon: load active user
    Render-->>Browser: current-user JSON
```
