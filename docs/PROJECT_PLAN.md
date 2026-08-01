# AI Help Desk Agent — Implementation Plan

## MVP architecture

The MVP uses a React single-page application, a REST API built with FastAPI, and a
PostgreSQL database. The browser never talks directly to PostgreSQL or OpenAI. The API
owns authentication, authorization, business rules, persistence, and AI calls.

```mermaid
flowchart LR
    U["User or support agent"] --> F["React + TypeScript SPA"]
    F -->|"JSON over HTTPS + JWT"| A["FastAPI REST API"]
    A -->|"SQLAlchemy"| D[("PostgreSQL")]
    A -->|"Server-side API call"| O["OpenAI API"]
    A -->|"No key or mock mode"| M["Deterministic mock AI"]
```

## Major technical decisions

1. **Synchronous SQLAlchemy 2.x:** Easier to understand and debug for an MVP. FastAPI
   runs synchronous endpoint functions in a thread pool. Async database access can be
   evaluated later only if measured usage demonstrates a need.
2. **REST API under `/api/v1`:** Versioning gives future breaking changes a migration path.
3. **JWT access tokens:** Appropriate for the separate React client. Phase 2 will keep
   authorization rules in the API, not merely in visible UI controls.
4. **Argon2 password hashing through `pwdlib`:** A modern password-hashing default.
   Passwords will never be stored or logged in plain text.
5. **Assignment fields on `Ticket`:** One ticket has zero or one current assignee, so a
   separate assignment table would add complexity before assignment history is needed.
6. **Separate `AIAnalysis` entity:** Keeps the AI response, confidence, and safe reasoning
   together and permits regeneration without bloating the primary ticket row.
7. **One comments table with `is_internal`:** API authorization will prevent end users
   from receiving internal comments.
8. **Mock-first AI integration:** `AI_MODE=mock` makes demos and tests deterministic and
   keeps the project runnable without a paid API key.
9. **Liveness and readiness endpoints:** `/health` proves the process is running;
   `/health/ready` also verifies PostgreSQL connectivity.
10. **Phase-oriented modules, not generic abstractions:** Routes, schemas, services,
    repositories, and models have clear jobs without a heavyweight framework layer.

## Main database entities and relationships

```mermaid
erDiagram
    USER ||--o{ TICKET : creates
    USER o|--o{ TICKET : "is assigned"
    USER ||--o{ TICKET_COMMENT : writes
    TICKET ||--o{ TICKET_COMMENT : contains
    TICKET ||--o| AI_ANALYSIS : has

    USER {
        uuid id PK
        string email UK
        string password_hash
        enum role
        boolean is_active
        datetime created_at
    }
    TICKET {
        uuid id PK
        string ticket_number UK
        uuid creator_id FK
        uuid assigned_agent_id FK
        string title
        text description
        string ai_summary
        enum category
        enum priority
        enum status
        datetime created_at
        datetime updated_at
        datetime resolved_at
    }
    TICKET_COMMENT {
        uuid id PK
        uuid ticket_id FK
        uuid author_id FK
        text body
        boolean is_internal
        datetime created_at
    }
    AI_ANALYSIS {
        uuid id PK
        uuid ticket_id FK
        string summary
        enum recommended_category
        enum recommended_priority
        json troubleshooting_steps
        float confidence_score
        boolean requires_human_support
        string reasoning_summary
        datetime created_at
    }
```

## Phase checklist

### Phase 1 — Planning and foundation

- [x] Inspect the starting workspace.
- [x] Record architecture and technical decisions.
- [x] Define entities and relationships.
- [x] Scaffold FastAPI, SQLAlchemy, Alembic, and tests.
- [x] Scaffold React, TypeScript, Vite, Router, API client, and page routes.
- [x] Configure PostgreSQL and services with Docker Compose.
- [x] Add environment examples, health endpoints, and setup documentation.
- [ ] Start all three containers together (requires Docker on the host).

### Phase 2 — Authentication and database

- [ ] Create the first Alembic migration and `User` model.
- [ ] Add role and active-state fields.
- [ ] Implement registration and unique-email validation.
- [ ] Hash passwords and verify password security.
- [ ] Implement login and short-lived JWT access tokens.
- [ ] Add authentication and role dependencies to protected routes.
- [ ] Connect the React authentication flow.
- [ ] Add an explicit CLI command to create a support agent.
- [ ] Test registration, login, invalid login, and protected endpoints.

### Phase 3 — Ticket management

- [ ] Add ticket and comment models plus migrations.
- [ ] Implement ticket creation, list, detail, and update endpoints.
- [ ] Enforce owner-only access for users and all-ticket access for agents.
- [ ] Add assignment, filtering, comments, and status transitions.
- [ ] Prevent users from receiving internal comments.
- [ ] Connect user and agent React pages.
- [ ] Test ticket ownership and agent capabilities.

### Phase 4 — AI triage

- [ ] Define and validate the structured Pydantic AI response.
- [ ] Implement deterministic mock analysis.
- [ ] Add the server-side OpenAI client and model configuration.
- [ ] Handle missing keys, invalid output, timeouts, and API failures.
- [ ] Add pre-submission troubleshooting review and explicit submission action.
- [ ] Persist analysis with the submitted ticket.
- [ ] Label generated content and keep human support available.
- [ ] Test validation and fallback behavior.

### Phase 5 — Testing and presentation

- [ ] Complete backend integration and authorization tests.
- [ ] Add frontend loading, empty, and error states.
- [ ] Add demo seed data and repeatable demo instructions.
- [ ] Add verified screenshots to the README.
- [ ] Document future improvements and interview talking points.

## Intentionally deferred

Email notifications, attachments, password-reset email, real-time chat, third-party chat
integrations, knowledge-base retrieval, SLAs, advanced analytics, multi-tenancy,
Kubernetes, and mobile apps remain future work. They are valuable, but would obscure the
MVP's core authentication, authorization, workflow, and AI-triage lessons.

